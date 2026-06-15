import aiosqlite
import time
import datetime

async def async_main():
    async with aiosqlite.connect('game.db') as db:
        # Создаем таблицу юзеров
        await db.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_id INTEGER UNIQUE,
            gold INTEGER DEFAULT 0,
            hp INTEGER DEFAULT 100,
            potion_expiry INTEGER DEFAULT 0,
            level INTEGER DEFAULT 1,
            xp INTEGER DEFAULT 0,
            business_tier INTEGER DEFAULT 0,
            business_time INTEGER DEFAULT 0,
            weapon_atk INTEGER DEFAULT 0,
            armor_def INTEGER DEFAULT 0,
            magic_atk INTEGER DEFAULT 0,
            pvp_rating INTEGER DEFAULT 1000
        )''')
        # Сразу создаем таблицу босса при старте
        await db.execute("CREATE TABLE IF NOT EXISTS boss (id INTEGER PRIMARY KEY, hp INTEGER, max_hp INTEGER, name TEXT, level INTEGER DEFAULT 1)")
        await db.execute("CREATE TABLE IF NOT EXISTS boss_damage (tg_id INTEGER PRIMARY KEY, damage INTEGER DEFAULT 0)")
        
        # Сразу создаем таблицу КВЕСТОВ при старте (это исправляет ошибку!)
        await db.execute("CREATE TABLE IF NOT EXISTS quests (tg_id INTEGER PRIMARY KEY, q_type TEXT, progress INTEGER, goal INTEGER, reward INTEGER, last_date TEXT, completed INTEGER DEFAULT 0)")
        
        await db.commit()

async def set_user(tg_id: int):
    async with aiosqlite.connect('game.db') as db:
        await db.execute("INSERT OR IGNORE INTO users (tg_id) VALUES (?)", (tg_id,))
        await db.commit()

async def add_gold(tg_id: int):
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT level FROM users WHERE tg_id = ?", (tg_id,)) as cursor:
            user = await cursor.fetchone()
        
        level = user['level'] if user else 1
        reward = 10 + ((level - 1) * 2) 
        
        await db.execute("UPDATE users SET gold = gold + ? WHERE tg_id = ?", (reward, tg_id))
        await db.commit()
        return reward

async def get_user_data(tg_id: int):
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row 
        async with db.execute("SELECT * FROM users WHERE tg_id = ?", (tg_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

async def finish_pvp(winner_id: int, loser_id: int):
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT gold FROM users WHERE tg_id = ?", (loser_id,)) as cursor:
            loser = await cursor.fetchone()
        
        stolen_gold = 0
        if loser and loser['gold'] > 0:
            stolen_gold = int(loser['gold'] * 0.1) 
            
        await db.execute("UPDATE users SET gold = gold + ?, pvp_rating = pvp_rating + 25 WHERE tg_id = ?", (stolen_gold, winner_id))
        await db.execute("UPDATE users SET gold = gold - ?, pvp_rating = pvp_rating - 25 WHERE tg_id = ?", (stolen_gold, loser_id))
        await db.commit()
        return stolen_gold

async def quick_heal(tg_id: int):
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT gold, hp, level FROM users WHERE tg_id = ?", (tg_id,)) as cursor:
            user = await cursor.fetchone()
        
        if user:
            max_hp = 100 + ((user['level'] - 1) * 25)
            if user['hp'] >= max_hp: return "full_hp", max_hp
            if user['gold'] >= 200:
                await db.execute("UPDATE users SET gold = gold - 200, hp = ? WHERE tg_id = ?", (max_hp, tg_id))
                await db.commit()
                return "success", max_hp
        return "no_gold", 0

async def apply_battle_result(tg_id: int, hp_left: int, gold_reward: int, xp_reward: int):
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT level, xp FROM users WHERE tg_id = ?", (tg_id,)) as cursor:
            user = await cursor.fetchone()
            
        if hp_left <= 0:
            await db.execute("UPDATE users SET hp = 1 WHERE tg_id = ?", (tg_id,))
            await db.commit()
            return False
        else:
            level = user['level']
            new_xp = user['xp'] + xp_reward
            leveled_up = False
            MAX_LEVEL = 10 
            
            while level < MAX_LEVEL and new_xp >= (level * 300):
                new_xp -= (level * 300)
                level += 1
                leveled_up = True
                
            if level >= MAX_LEVEL:
                level = MAX_LEVEL
                new_xp = 0

            if leveled_up:
                new_max_hp = 100 + ((level - 1) * 25)
                await db.execute("UPDATE users SET hp = ?, gold = gold + ?, level = ?, xp = ? WHERE tg_id = ?", 
                                 (new_max_hp, gold_reward, level, new_xp, tg_id))
                await db.commit()
                return True
            else:
                await db.execute("UPDATE users SET hp = ?, gold = gold + ?, xp = ? WHERE tg_id = ?", 
                                 (hp_left, gold_reward, new_xp, tg_id))
                await db.commit()
                return False

async def buy_business(tg_id: int, tier: int, price: int):
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT gold FROM users WHERE tg_id = ?", (tg_id,)) as cursor:
            user = await cursor.fetchone()
        if user and user['gold'] >= price:
            await db.execute("UPDATE users SET gold = gold - ?, business_tier = ?, business_time = 0 WHERE tg_id = ?", 
                             (price, tier, tg_id))
            await db.commit()
            return True
        return False

async def collect_business(tg_id: int):
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT business_tier, business_time FROM users WHERE tg_id = ?", (tg_id,)) as cursor:
            user = await cursor.fetchone()
        if not user or user['business_tier'] == 0: return "no_biz", 0
            
        current_time = int(time.time())
        if current_time >= user['business_time']:
            rewards = {1: 1000, 2: 2500, 3: 5000}
            reward = rewards[user['business_tier']]
            await db.execute("UPDATE users SET gold = gold + ?, business_time = ? WHERE tg_id = ?", (reward, current_time + 86400, tg_id))
            await db.commit()
            return "success", reward
        else:
            return "wait", user['business_time'] - current_time

async def buy_item(tg_id: int, price: int, slot: str, boost: int):
    columns = {"weapon": "weapon_atk", "armor": "armor_def", "magic": "magic_atk"}
    db_col = columns.get(slot)
    
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(f"SELECT gold, {db_col} FROM users WHERE tg_id = ?", (tg_id,)) as cursor:
            user = await cursor.fetchone()
            
        if not user: return "error"
        if user[db_col] >= boost: return "downgrade"
            
        if user['gold'] >= price:
            await db.execute(f"UPDATE users SET gold = gold - ?, {db_col} = ? WHERE tg_id = ?", (price, boost, tg_id))
            await db.commit()
            return "success"
        return "no_gold"

async def give_money_admin(tg_id: int, amount: int):
    async with aiosqlite.connect('game.db') as db:
        await db.execute("UPDATE users SET gold = gold + ? WHERE tg_id = ?", (amount, tg_id))
        await db.commit()

# --- БОССЫ ---
async def get_top_players():
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT tg_id, pvp_rating FROM users ORDER BY pvp_rating DESC LIMIT 5") as cursor:
            return await cursor.fetchall()

async def get_boss():
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM boss WHERE id = 1") as cursor:
            boss = await cursor.fetchone()
            
        if not boss:
            await db.execute("INSERT INTO boss (id, hp, max_hp, name, level) VALUES (1, 5000, 5000, 'Дракон', 1)")
            await db.commit()
            async with db.execute("SELECT * FROM boss WHERE id = 1") as cursor:
                boss = await cursor.fetchone()
        return dict(boss)

async def damage_boss(tg_id: int, damage: int):
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        await db.execute("INSERT OR IGNORE INTO boss_damage (tg_id, damage) VALUES (?, 0)", (tg_id,))
        await db.execute("UPDATE boss_damage SET damage = damage + ? WHERE tg_id = ?", (damage, tg_id))
        
        async with db.execute("SELECT * FROM boss WHERE id = 1") as cursor:
            boss = await cursor.fetchone()
            
        new_hp = boss['hp'] - damage
        
        if new_hp <= 0:
            async with db.execute("SELECT tg_id, damage FROM boss_damage WHERE damage >= 500") as cursor:
                contributors = await cursor.fetchall()
                
            for player in contributors:
                await db.execute("UPDATE users SET gold = gold + 500 WHERE tg_id = ?", (player['tg_id'],))
            
            await db.execute("DELETE FROM boss_damage")
            
            next_lvl = boss['level'] + 1
            new_max_hp = 5000 + ((next_lvl - 1) * 2500)
            await db.execute("UPDATE boss SET hp = ?, max_hp = ?, level = ? WHERE id = 1", (new_max_hp, new_max_hp, next_lvl))
            await db.commit()
            
            return True, [p['tg_id'] for p in contributors]
        else:
            await db.execute("UPDATE boss SET hp = ? WHERE id = 1", (new_hp,))
            await db.commit()
            return False, []

async def get_user_boss_damage(tg_id: int):
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT damage FROM boss_damage WHERE tg_id = ?", (tg_id,)) as cursor:
            row = await cursor.fetchone()
            return row['damage'] if row else 0

# --- ЕЖЕДНЕВНЫЕ КВЕСТЫ ---
async def get_quest(tg_id: int):
    today = datetime.date.today().isoformat()
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        
        # Перестраховка на всякий случай
        await db.execute("CREATE TABLE IF NOT EXISTS quests (tg_id INTEGER PRIMARY KEY, q_type TEXT, progress INTEGER, goal INTEGER, reward INTEGER, last_date TEXT, completed INTEGER DEFAULT 0)")
        await db.commit()
        
        async with db.execute("SELECT * FROM quests WHERE tg_id = ?", (tg_id,)) as cursor:
            quest = await cursor.fetchone()
            
        if not quest or quest['last_date'] != today:
            q_types = [
                ('hunt', 5, 500),    
                ('farm', 3, 300),    
                ('boss', 1000, 800)  
            ]
            import random
            q = random.choice(q_types)
            await db.execute("INSERT OR REPLACE INTO quests (tg_id, q_type, progress, goal, reward, last_date, completed) VALUES (?, ?, 0, ?, ?, ?, 0)",
                             (tg_id, q[0], q[1], q[2], today))
            await db.commit()
            async with db.execute("SELECT * FROM quests WHERE tg_id = ?", (tg_id,)) as cursor:
                quest = await cursor.fetchone()
        return dict(quest)

async def update_quest(tg_id: int, action_type: str, amount: int = 1):
    today = datetime.date.today().isoformat()
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        
        # Тоже перестраховываемся, чтобы база не ругалась, если таблицы нет
        await db.execute("CREATE TABLE IF NOT EXISTS quests (tg_id INTEGER PRIMARY KEY, q_type TEXT, progress INTEGER, goal INTEGER, reward INTEGER, last_date TEXT, completed INTEGER DEFAULT 0)")
        await db.commit()
        
        async with db.execute("SELECT * FROM quests WHERE tg_id = ? AND last_date = ? AND completed = 0", (tg_id, today)) as cursor:
            quest = await cursor.fetchone()
            
        if quest and quest['q_type'] == action_type:
            new_progress = min(quest['goal'], quest['progress'] + amount)
            await db.execute("UPDATE quests SET progress = ? WHERE tg_id = ?", (new_progress, tg_id))
            await db.commit()

async def complete_quest(tg_id: int):
    today = datetime.date.today().isoformat()
    async with aiosqlite.connect('game.db') as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM quests WHERE tg_id = ? AND last_date = ? AND completed = 0", (tg_id, today)) as cursor:
            quest = await cursor.fetchone()
            
        if quest and quest['progress'] >= quest['goal']:
            await db.execute("UPDATE users SET gold = gold + ? WHERE tg_id = ?", (quest['reward'], tg_id))
            await db.execute("UPDATE quests SET completed = 1 WHERE tg_id = ?", (tg_id,))
            await db.commit()
            return quest['reward']
    return 0