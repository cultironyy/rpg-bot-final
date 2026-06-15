import random
import asyncio
import os
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiogram.filters import CommandStart, Command
from keyboards.inline import main_kb
from keyboards.reply import bottom_kb
from database.requests import *

router = Router()

#УМНЫЙ ПОИСК КАРТИНОК
def get_img_file(name):
    # 
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    path = os.path.join(base_dir, "images", name)
    if os.path.exists(path):
        return FSInputFile(path)
    
   
    alt_path = os.path.join(os.getcwd(), "images", name)
    if os.path.exists(alt_path):
        return FSInputFile(alt_path)
        
    return None 

# ГЛОБАЛЬНЫЕ ПЕРЕМЕННЫЕ АРЕНЫ 
pvp_queue = None 
active_battles = {} 
user_events = {} 

def pvp_action_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚔️ Удар мечом", callback_data="pvp_attack"),
         InlineKeyboardButton(text="🔮 Магия (20 MP)", callback_data="pvp_magic")],
        [InlineKeyboardButton(text="🛡 Блок (-70% урон)", callback_data="pvp_block"),
         InlineKeyboardButton(text="🧘 Медитация (+25 MP)", callback_data="pvp_meditate")],
        [InlineKeyboardButton(text="🏃 Сдаться", callback_data="pvp_flee")]
    ])

# ================= СТАРТ И ГЛАВНОЕ МЕНЮ =================
@router.message(CommandStart())
async def cmd_start(message: Message):
    await set_user(message.from_user.id)
    await message.answer("Добро пожаловать в RPG! Твои быстрые кнопки внизу 👇", reply_markup=bottom_kb())
    
    img = get_img_file("menu.jpg")
    if img:
        await message.answer_photo(photo=img, caption="Главное меню:", reply_markup=main_kb())
    else:
        await message.answer("Главное меню:", reply_markup=main_kb())

@router.message(F.text == "📱 Главное меню")
async def text_main_menu(message: Message):
    img = get_img_file("menu.jpg")
    if img:
        await message.answer_photo(photo=img, caption="Главное меню:", reply_markup=main_kb())
    else:
        await message.answer("Главное меню:", reply_markup=main_kb())

# =================👤 ПРОФИЛЬ ИГРОКА =================
@router.message(Command("profile"))
@router.message(F.text == "👤 Профиль")
async def profile(message: Message):
    user_data = await get_user_data(message.from_user.id)
    if not user_data:
        await set_user(message.from_user.id)
        user_data = await get_user_data(message.from_user.id)
        
    level = user_data['level']
    gold = user_data['gold']
    hp = user_data['hp']
    pvp_rating = user_data['pvp_rating']
    business_tier = user_data['business_tier']
    xp = user_data['xp']
    
    total_atk = 10 + user_data['weapon_atk'] + user_data['magic_atk']
    total_def = 5 + user_data['armor_def']
    max_hp = 100 + ((level - 1) * 25)
    xp_needed = level * 300 
    
    biz_names = {0: "Нет бизнеса", 1: "Ларёк 🥉", 2: "Таверна 🥈", 3: "Золотая Шахта 🥇"}
    xp_text = "МАКС. УРОВЕНЬ 👑" if level >= 10 else f"{xp}/{xp_needed} XP"
    
    await message.answer(
        f"👤 Твой профиль:\n"
        f"🏅 Уровень: {level} ({xp_text})\n"
        f"🏆 PvP Рейтинг: {pvp_rating} ⚔️\n"
        f"🏢 Бизнес: {biz_names.get(business_tier, 'Нет бизнеса')}\n"
        f"💰 Золото: {gold}\n"
        f"❤️ HP: {hp} / {max_hp}\n\n"
        f"⚔️ Атака: {total_atk} | 🛡 Защита: {total_def}"
    )

# =================⛏ ФАРМ ЗОЛОТА =================
@router.message(F.text == "⛏ Фарм")
async def text_farm(message: Message):
    reward = await add_gold(message.from_user.id)
    await update_quest(message.from_user.id, 'farm', 1) 
    
    img = get_img_file("farm.jpg")
    if img:
        await message.answer_photo(photo=img, caption=f"⛏ Ты поработал в шахте и получил {reward} золота!")
    else:
        await message.answer(f"⛏ Ты поработал в шахте и получил {reward} золота!")

# =================📜 ЕЖЕДНЕВНЫЕ КВЕСТЫ =================
@router.message(F.text == "📜 Квесты")
async def quest_menu(message: Message):
    quest = await get_quest(message.from_user.id)
    if not quest:
        await message.answer("У тебя пока нет активных заданий.")
        return
        
    q_names = {
        'hunt': "⚔️ Убить монстров в Лесу",
        'farm': "⛏ Поработать в Шахте",
        'boss': "🐲 Нанести урон Мировому Боссу"
    }
    
    status = "✅ ВЫПОЛНЕНО" if quest['completed'] else f"{quest['progress']} / {quest['goal']}"
    text = (f"📜 Твое ежедневное задание:\n\n"
            f"🎯 {q_names.get(quest['q_type'], 'Задание')}\n"
            f"📊 Прогресс: {status}\n"
            f"💰 Награда: {quest['reward']} 💰\n")
    
    kb = []
    if quest['progress'] >= quest['goal'] and not quest['completed']:
        kb.append([InlineKeyboardButton(text="🎁 Забрать награду", callback_data="claim_quest")])
        
    await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb) if kb else None)

@router.callback_query(F.data == "claim_quest")
async def claim_quest_reward_btn(callback: CallbackQuery):
    reward = await complete_quest(callback.from_user.id)
    if reward > 0:
        await callback.message.edit_text(f"🎉 Задание выполнено!\nТы получил {reward} 💰!")
    else:
        await callback.answer("❌ Задание еще не выполнено или награда уже забрана!", show_alert=True)

# =================🎲 ТАВЕРНА (КАЗИНО) =================
@router.message(F.text == "🎲 Таверна")
async def tavern_menu(message: Message):
    await message.answer(
        "🍻 Добро пожаловать в Таверну 'Пьяный Гоблин'!\n"
        "Здесь можно просадить всё золото или стать миллионером. Заведение всегда в плюсе!\n\n"
        "Выбирай игру:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎰 Слоты (Ставка 500 💰)", callback_data="casino_slots")],
            [InlineKeyboardButton(text="🎲 Кости (Ставка 1000 💰)", callback_data="casino_dice")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")]
        ])
    )

@router.callback_query(F.data.startswith("casino_"))
async def play_casino(callback: CallbackQuery):
    game = callback.data.split("_")[1]
    user_id = callback.from_user.id
    user_data = await get_user_data(user_id)
    
    if game == "slots":
        bet = 500
        if user_data['gold'] < bet:
            return await callback.answer("❌ У тебя нет 500 💰 для игры в Слоты!", show_alert=True)
        
        async with aiosqlite.connect('game.db') as db:
            await db.execute("UPDATE users SET gold = gold - ? WHERE tg_id = ?", (bet, user_id))
            await db.commit()
            
        await callback.message.edit_text("🎰 Автомат крутится... Ставка принята!")
        dice_msg = await callback.message.answer_dice(emoji="🎰")
        await asyncio.sleep(2.2) 
        
        val = dice_msg.dice.value
        win_amount = 0
        if val == 64: 
            win_amount = bet * 50
            msg = f"🎰 ДЖЕКПОТ!!! 7️⃣7️⃣7️⃣\nТы сорвал банк и выиграл {win_amount} 💰!"
        elif val in [1, 22, 43]: 
            win_amount = bet * 10
            msg = f"🎰 Линия совпала!\nТы выиграл {win_amount} 💰!"
        else:
            msg = "🎰 Ничего не совпало. Твое золото уходит Таверне! 💸"
            
        if win_amount > 0:
            await give_money_admin(user_id, win_amount)
                
        await callback.message.answer(msg, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎰 Крутить еще (500 💰)", callback_data="casino_slots")],
            [InlineKeyboardButton(text="⬅️ В меню", callback_data="main_menu")]
        ]))

    elif game == "dice":
        bet = 1000
        if user_data['gold'] < bet:
            return await callback.answer("❌ У тебя нет 1,000 💰 для игры в Кости!", show_alert=True)
            
        async with aiosqlite.connect('game.db') as db:
            await db.execute("UPDATE users SET gold = gold - ? WHERE tg_id = ?", (bet, user_id))
            await db.commit()
            
        await callback.message.edit_text("🎲 Бросаем кости! Нужно выкинуть 5 или 6 для победы...")
        dice_msg = await callback.message.answer_dice(emoji="🎲")
        await asyncio.sleep(3.0) 
        
        val = dice_msg.dice.value
        if val >= 5:
            win_amount = bet * 2
            msg = f"🎲 Выпало {val}! Отличный бросок. Ты забираешь {win_amount} 💰!"
            await give_money_admin(user_id, win_amount)
        else:
            msg = f"🎲 Выпало {val}... Казино забирает твою ставку! 💸"
            
        await callback.message.answer(msg, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎲 Бросить еще (1000 💰)", callback_data="casino_dice")],
            [InlineKeyboardButton(text="⬅️ В меню", callback_data="main_menu")]
        ]))

# =================🐲 МИРОВОЙ БОСС =================
@router.message(F.text == "🐲 Босс")
async def boss_menu(message: Message):
    boss = await get_boss()
    my_dmg = await get_user_boss_damage(message.from_user.id)
    reward_status = "✅ Твой вклад ок! Ты получишь 500 💰 при смерти босса." if my_dmg >= 500 else f"⚠️ Нанеси еще {500 - my_dmg} урона, чтобы претендовать на 500 💰!"
    
    user_data = await get_user_data(message.from_user.id)
    p_atk = 10 + user_data['weapon_atk'] + user_data['magic_atk']
    
    img = get_img_file("boss.jpg")
    caption_text = (
        f"🐲 Мировой Босс: {boss['name']} [Ур. {boss['level']}]\n"
        f"❤️ HP: {boss['hp']} / {boss['max_hp']}\n\n"
        f"📊 Твой текущий урон боссу: {my_dmg} ⚔️\n"
        f"📢 {reward_status}\n\n"
        f"⚔️ Твой разовый удар нанесет: {p_atk} урона!\n\n"
        f"Нажми кнопку, чтобы атаковать:"
    )
    
    if img:
        await message.answer_photo(photo=img, caption=caption_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⚔️ Ударить босса", callback_data="boss_attack")]]))
    else:
        await message.answer(caption_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⚔️ Ударить босса", callback_data="boss_attack")]]))

@router.callback_query(F.data == "boss_attack")
async def attack_boss(callback: CallbackQuery):
    user_data = await get_user_data(callback.from_user.id)
    dmg = 10 + user_data['weapon_atk'] + user_data['magic_atk']
    
    await update_quest(callback.from_user.id, 'boss', dmg) 
    boss_killed, _ = await damage_boss(callback.from_user.id, dmg) 
    boss = await get_boss()
    
    if boss_killed:
        text_killed = (
            f"🎉 ДРАКОН {boss['level'] - 1} УРОВНЯ ПОВЕРЖЕН!\n"
            f"💰 Все участники рейда, нанесшие более 500 урона, получили по 500 золота!\n\n"
            f"♻️ Из пепла восстал новый защитник подземелья:\n"
            f"🐲 Босс: {boss['name']} [Ур. {boss['level']}]\n"
            f"❤️ HP: {boss['hp']} / {boss['max_hp']}"
        )
        try:
            await callback.message.edit_caption(caption=text_killed, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⚔️ Начать новый бой", callback_data="boss_attack")]]))
        except:
            await callback.message.edit_text(text_killed, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⚔️ Начать новый бой", callback_data="boss_attack")]]))
    else:
        my_dmg = await get_user_boss_damage(callback.from_user.id)
        reward_status = "✅ Вклад зачтен (+500 💰 гарантировано)" if my_dmg >= 500 else f"⚠️ До награды нужно еще {500 - my_dmg} урона"
        await callback.answer(f"Нанесено {dmg} урона!", show_alert=False)
        
        text_alive = (
            f"🐲 Мировой Босс: {boss['name']} [Ур. {boss['level']}]\n"
            f"❤️ HP: {boss['hp']} / {boss['max_hp']}\n\n"
            f"📊 Твой общий урон: {my_dmg} ⚔️ ({reward_status})\n\n"
            f"Нажми кнопку, чтобы нанести удар!"
        )
        try:
            await callback.message.edit_caption(caption=text_alive, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⚔️ Ударить босса", callback_data="boss_attack")]]))
        except:
            await callback.message.edit_text(text_alive, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⚔️ Ударить босса", callback_data="boss_attack")]]))

# =================⚔️ PVP АРЕНА С МАНУАЛЬНЫМ УПРАВЛЕНИЕМ =================
@router.message(F.text == "⚔️ Арена (PvP)")
async def pvp_search(message: Message):
    global pvp_queue, active_battles
    user_id = message.from_user.id
    if user_id in active_battles: return await message.answer("❌ Ты уже находишься в бою!")
    if pvp_queue == user_id: return await message.answer("⏳ Ты уже в очереди! Ожидай противника...")
    
    user_data = await get_user_data(user_id)
    if user_data['hp'] <= 10: return await message.answer("❌ У тебя слишком мало HP для Арены! Вылечись.")

    if pvp_queue is None:
        pvp_queue = user_id
        await message.answer("🔍 Поиск противника... Ожидай...")
        return
        
    p1_id = pvp_queue
    p2_id = user_id
    pvp_queue = None 
    
    p1_data = await get_user_data(p1_id)
    p2_data = await get_user_data(p2_id)
    
    p1_max_mp = 50 + ((p1_data['level'] - 1) * 10)
    p2_max_mp = 50 + ((p2_data['level'] - 1) * 10)
    p1_max_hp = 100 + ((p1_data['level'] - 1) * 25)
    p2_max_hp = 100 + ((p2_data['level'] - 1) * 25)
    
    battle = {
        "p1": p1_id, "p2": p2_id,
        "p1_name": "Игрок 1", "p2_name": message.from_user.first_name,
        "p1_hp": p1_max_hp, "p2_hp": p2_max_hp,
        "p1_max_hp": p1_max_hp, "p2_max_hp": p2_max_hp,
        "p1_mp": p1_max_mp, "p2_mp": p2_max_mp,
        "p1_max_mp": p1_max_mp, "p2_max_mp": p2_max_mp,
        "p1_atk": 10 + p1_data['weapon_atk'] + p1_data['magic_atk'], "p2_atk": 10 + p2_data['weapon_atk'] + p2_data['magic_atk'],
        "p1_def": 5 + p1_data['armor_def'], "p2_def": 5 + p2_data['armor_def'],
        "p1_blocking": False, "p2_blocking": False, "turn": p1_id 
    }
    
    active_battles[p1_id] = battle
    active_battles[p2_id] = battle
    
    await message.answer(f"⚔️ ПРОТИВНИК НАЙДЕН!\nОжидай ход противника...")
    await message.bot.send_message(p1_id, f"⚔️ ПРОТИВНИК НАЙДЕН! Твой враг: {message.from_user.first_name}.\n\n🔥 ТВОЙ ХОД! Выбирай действие:", reply_markup=pvp_action_kb())

@router.callback_query(F.data.startswith("pvp_"))
async def pvp_turn(callback: CallbackQuery):
    user_id = callback.from_user.id
    if user_id not in active_battles: return await callback.answer("Бой уже окончен или не найден!", show_alert=True)
    battle = active_battles[user_id]
    if battle['turn'] != user_id: return await callback.answer("Сейчас ход противника! Жди.", show_alert=True)
        
    p = 'p1' if user_id == battle['p1'] else 'p2'
    e = 'p2' if p == 'p1' else 'p1'
    enemy_id = battle[e]
    
    if callback.data == "pvp_flee":
        stolen = await finish_pvp(enemy_id, user_id)
        await callback.message.edit_text(f"🏃 Ты сбежал! Потеряно {stolen} золота и -25 Рейтинга.")
        await callback.bot.send_message(enemy_id, f"🏆 Противник сбежал!\nТы победил, получил +25 Рейтинга и украл {stolen} золота!")
        del active_battles[battle['p1']]
        del active_battles[battle['p2']]
        return

    dmg = 0
    log_msg = ""

    if callback.data == "pvp_magic":
        user_data = await get_user_data(user_id)
        if user_data['magic_atk'] == 0: return await callback.answer("❌ Ты не знаешь заклинаний! Купи свитки.", show_alert=True)
        if battle[f'{p}_mp'] < 20: return await callback.answer("🧪 Мало маны! Нужно 20 MP.", show_alert=True)
        battle[f'{p}_mp'] -= 20
        dmg = battle[f'{p}_atk']
        log_msg = "🔮 выпустил буйство стихий"
        if battle[f'{e}_blocking']:
            dmg = int(dmg * 0.5)
            battle[f'{e}_blocking'] = False
            log_msg += " (враг заблокировал щитом! 🛡)"
        if dmg < 1: dmg = 1
        battle[f'{e}_hp'] -= dmg

    elif callback.data == "pvp_block":
        battle[f'{p}_blocking'] = True
        log_msg = "🛡 встал в защитную стойку (-70% урона)"
        battle[f'{p}_mp'] = min(battle[f'{p}_max_mp'], battle[f'{p}_mp'] + 5)

    elif callback.data == "pvp_meditate":
        battle[f'{p}_mp'] = min(battle[f'{p}_max_mp'], battle[f'{p}_mp'] + 25)
        log_msg = "🧘 восстановил +25 маны 🧪"

    elif callback.data == "pvp_attack":
        is_exhausted = battle[f'{p}_mp'] < 15
        dmg_multiplier = 0.7 if is_exhausted else 1.0
        base_dmg = battle[f'{p}_atk'] - battle[f'{e}_def']
        if base_dmg < 1: base_dmg = 1
        dmg = int(base_dmg * dmg_multiplier)
        log_msg = "⚔️ нанес рубящий удар мечом"
        if is_exhausted: log_msg += " [Истощение: -30% урона]"
        if random.random() < 0.15:
            dmg = int(dmg * 1.5)
            log_msg += " 🔥 КРИТ х1.5!"
        if random.random() < 0.15 and not battle[f'{e}_blocking']:
            dmg = 0
            log_msg += " 💨 но противник УВЕРНУЛСЯ!"
        elif battle[f'{e}_blocking']:
            dmg = int(dmg * 0.3)
            battle[f'{e}_blocking'] = False
            log_msg += " 🛡 удар пришелся в БЛОК!"
        if dmg < 1 and "УВЕРНУЛСЯ" not in log_msg: dmg = 1
        battle[f'{e}_hp'] -= dmg
        battle[f'{p}_mp'] = min(battle[f'{p}_max_mp'], battle[f'{p}_mp'] + 3)

    if battle[f'{e}_hp'] <= 0:
        stolen = await finish_pvp(user_id, enemy_id)
        await callback.message.edit_text(f"🏆 ТЫ ОДОЛЕЛ ПРОТИВНИКА!\nНаграда: +25 Рейтинга и {stolen} золота!")
        await callback.bot.send_message(enemy_id, f"💀 ТЫ ПРОИГРАЛ...\nТебя сразили на Арене. Потеряно {stolen} золота и -25 Рейтинга.")
        del active_battles[battle['p1']]
        del active_battles[battle['p2']]
        return

    battle['turn'] = enemy_id
    p_ex = " 😫" if battle[f'{p}_mp'] < 15 else ""
    e_ex = " 😫" if battle[f'{e}_mp'] < 15 else ""
    
    await callback.message.edit_text(
        f"Вы выбрали: {log_msg}\nРезультат: {dmg} урона.\n\n"
        f"❤️ Ваше HP: {battle[f'{p}_hp']}/{battle[f'{p}_max_hp']} | 🧪 MP: {battle[f'{p}_mp']}/{battle[f'{p}_max_mp']}{p_ex}\n"
        f"💙 HP врага: {max(0, battle[f'{e}_hp'])}/{battle[f'{e}_max_hp']} | 🧪 MP врага: {battle[f'{e}_mp']}/{battle[f'{e}_max_mp']}{e_ex}\n\n"
        f"⏳ Ожидайте ход противника..."
    )
    await callback.bot.send_message(
        enemy_id,
        f"Враг выбрал: {log_msg}\nВы получили {dmg} урона.\n\n"
        f"❤️ Ваше HP: {battle[f'{e}_hp']}/{battle[f'{e}_max_hp']} | 🧪 MP: {battle[f'{e}_mp']}/{battle[f'{e}_max_mp']}{e_ex}\n"
        f"💙 HP врага: {battle[f'{p}_hp']}/{battle[f'{p}_max_hp']} | 🧪 MP врага: {battle[f'{p}_mp']}/{battle[f'{p}_max_mp']}{p_ex}\n\n"
        f"🔥 ТВОЙ ХОД! Выбирай действие:",
        reply_markup=pvp_action_kb()
    )

# ================= ТОРГОВЫЙ ГРАНД-БАЗАР (МАГАЗИН) =================
@router.message(F.text == "🛒 Магазин")
async def text_shop(message: Message):
    await message.answer(
        "🛒 Гранд-Базар\nВыбери категорию:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⚔️ Оружие", callback_data="cat_weapons"), InlineKeyboardButton(text="🛡 Броня", callback_data="cat_armor")],
            [InlineKeyboardButton(text="🔮 Магия", callback_data="cat_magic"), InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")]
        ])
    )

@router.callback_query(F.data == "shop")
async def shop_callback(callback: CallbackQuery):
    try: await callback.message.delete()
    except: pass
    await callback.message.answer(
        "🛒 Гранд-Базар\nВыбери категорию:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⚔️ Оружие", callback_data="cat_weapons"), InlineKeyboardButton(text="🛡 Броня", callback_data="cat_armor")],
            [InlineKeyboardButton(text="🔮 Магия", callback_data="cat_magic"), InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")]
        ])
    )

@router.callback_query(F.data == "cat_weapons")
async def shop_weapons(callback: CallbackQuery):
    await callback.message.edit_text("⚔️ Кузница Оружия:", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Палка (+5 АТК) — 150 💰", callback_data="buyitem_weapon_150_5")],
        [InlineKeyboardButton(text="Ржавый меч (+10 АТК) — 300 💰", callback_data="buyitem_weapon_300_10")],
        [InlineKeyboardButton(text="Стальной меч (+15 АТК) — 500 💰", callback_data="buyitem_weapon_500_15")],
        [InlineKeyboardButton(text="Серебряный клинок (+25 АТК) — 800 💰", callback_data="buyitem_weapon_800_25")],
        [InlineKeyboardButton(text="Секира Орков (+35 АТК) — 1200 💰", callback_data="buyitem_weapon_1200_35")],
        [InlineKeyboardButton(text="Меч Паладина (+50 АТК) — 2500 💰", callback_data="buyitem_weapon_2500_50")],
        [InlineKeyboardButton(text="Экскалибур (+100 АТК) — 5000 💰", callback_data="buyitem_weapon_5000_100")],
        [InlineKeyboardButton(text="Клинок Хаоса (+200 АТК) — 10000 💰", callback_data="buyitem_weapon_10000_200")],
        [InlineKeyboardButton(text="Коса Смерти (+500 АТК) — 25000 💰", callback_data="buyitem_weapon_25000_500")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="shop")]
    ]))

@router.callback_query(F.data == "cat_armor")
async def shop_armor(callback: CallbackQuery):
    await callback.message.edit_text("🛡 Мастерская Брони:", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Рваная одежда (+2 ЗЩТ) — 50 💰", callback_data="buyitem_armor_50_2")],
        [InlineKeyboardButton(text="Кожанка (+5 ЗЩТ) — 150 💰", callback_data="buyitem_armor_150_5")],
        [InlineKeyboardButton(text="Кольчуга (+15 ЗЩТ) — 500 💰", callback_data="buyitem_armor_500_15")],
        [InlineKeyboardButton(text="Стальные латы (+30 ЗЩТ) — 1000 💰", callback_data="buyitem_armor_1000_30")],
        [InlineKeyboardButton(text="Мифриловый нагрудник (+50 ЗЩТ) — 2500 💰", callback_data="buyitem_armor_2500_50")],
        [InlineKeyboardButton(text="Броня Титана (+100 ЗЩТ) — 5000 💰", callback_data="buyitem_armor_5000_100")],
        [InlineKeyboardButton(text="Доспехи Дракона (+250 ЗЩТ) — 12000 💰", callback_data="buyitem_armor_12000_250")],
        [InlineKeyboardButton(text="Щит Богов (+500 ЗЩТ) — 30000 💰", callback_data="buyitem_armor_30000_500")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="shop")]
    ]))

@router.callback_query(F.data == "cat_magic")
async def shop_magic(callback: CallbackQuery):
    await callback.message.edit_text("🔮 Башня Мага:", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Магические Искры (+10 МАГ) — 400 💰", callback_data="buyitem_magic_400_10")],
        [InlineKeyboardButton(text="Огненный шар (+50 МАГ) — 2000 💰", callback_data="buyitem_magic_2000_50")],
        [InlineKeyboardButton(text="Ледяная стрела (+80 МАГ) — 3500 💰", callback_data="buyitem_magic_3500_80")],
        [InlineKeyboardButton(text="Цепная Молния (+150 МАГ) — 7000 💰", callback_data="buyitem_magic_7000_150")],
        [InlineKeyboardButton(text="Метеоритный дождь (+300 МАГ) — 15000 💰", callback_data="buyitem_magic_15000_300")],
        [InlineKeyboardButton(text="Дыхание Дракона (+600 МАГ) — 28000 💰", callback_data="buyitem_magic_28000_600")],
        [InlineKeyboardButton(text="Черная Дыра (+1000 МАГ) — 50000 💰", callback_data="buyitem_magic_50000_1000")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="shop")]
    ]))

@router.callback_query(F.data.startswith("buyitem_"))
async def buy_equipment(callback: CallbackQuery):
    parts = callback.data.split("_") 
    status = await buy_item(callback.from_user.id, int(parts[2]), parts[1], int(parts[3]))
    if status == "success": await callback.answer("✅ Успешно экипировано!", show_alert=True)
    elif status == "downgrade": await callback.answer("🛑 Твой текущий предмет мощнее!", show_alert=True)
    else: await callback.answer("❌ Недостаточно золота!", show_alert=True)

# =================🌲 ПОХОД В ЛЕС И СЛУЧАЙНЫЕ СОБЫТИЯ =================
@router.callback_query(F.data == "forest")
async def forest_menu(callback: CallbackQuery):
    try: await callback.message.delete()
    except: pass
    await callback.message.answer(
        "🌲 Темный Лес\nЗдесь обитают монстры и прячутся случайные сокровища!",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🟢 Слайм", callback_data="fight_slime")],
            [InlineKeyboardButton(text="🟡 Гоблин", callback_data="fight_goblin")],
            [InlineKeyboardButton(text="🔴 Орк", callback_data="fight_orc")],
            [InlineKeyboardButton(text="⬅️ Назад в меню", callback_data="main_menu")]
        ])
    )

@router.callback_query(F.data.startswith("fight_"))
async def fight_monster(callback: CallbackQuery):
    user_id = callback.from_user.id
    await callback.answer()
    try: await callback.message.delete()
    except: pass
    
    if random.random() < 0.25:
        event_type = random.choice(["chest", "merchant", "ambush"])
        if event_type == "chest":
            user_events[user_id] = "chest"
            return await callback.message.answer("📦 СОБЫТИЕ: Древний Сундук!\nВы нашли сундук. От него веет магией, но внутри может быть ловушка!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔓 Открыть сундук", callback_data="evt_open_chest")], [InlineKeyboardButton(text="🏃 Пройти мимо", callback_data="main_menu")]]))
        elif event_type == "merchant":
            user_events[user_id] = "merchant"
            return await callback.message.answer("🧙 СОБЫТИЕ: Бродячий Купец!\nКупец предлагает купить Экскалибур паладина всего за 3,000 💰!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⚔️ Купить за 3000💰", callback_data="evt_buy_sword")], [InlineKeyboardButton(text="🏃 Уйти", callback_data="main_menu")]]))
        elif event_type == "ambush":
            user_events[user_id] = "ambush"
            return await callback.message.answer("🏹 СОБЫТИЕ: Засада Разбойников!\nВас окружили бандиты! Требуют 1,000 💰 за жизнь!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="💸 Откупиться (1000 💰)", callback_data="evt_pay_bandits")], [InlineKeyboardButton(text="🗡 Сражаться!", callback_data="evt_fight_bandits")]]))

    monster_type = callback.data.split("_")[1]
    monsters = {
        "slime": ("Слайм 🟢", 50, 12, 20, 10),
        "goblin": ("Гоблин 🟡", 250, 35, 80, 50),
        "orc": ("Орк-Берсерк 🔴", 800, 100, 300, 200)
    }
    m_name, m_hp, m_atk, m_reward, m_xp = monsters[monster_type]
    user_data = await get_user_data(user_id)
    p_hp = user_data['hp']
    p_atk = 10 + user_data['weapon_atk'] + user_data['magic_atk']
    p_def = 5 + user_data['armor_def']
    
    if p_hp <= 10: return await callback.message.answer("❌ Мало здоровья! Сначала вылечись.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Меню", callback_data="main_menu")]]))

    dmg_to_monster = p_atk 
    dmg_to_player = max(1, m_atk - p_def)
        
    while p_hp > 0 and m_hp > 0:
        m_hp -= dmg_to_monster
        if m_hp <= 0: break
        p_hp -= dmg_to_player

    battle_id = random.randint(1000, 9999)

    if p_hp > 0:
        await update_quest(user_id, 'hunt', 1) 
        leveled_up = await apply_battle_result(user_id, p_hp, m_reward, m_xp)
        lvl_msg = "\n🎉 ПОВЫШЕНИЕ УРОВНЯ! Здоровье восстановлено." if leveled_up else ""
        
        img = get_img_file("win.jpg")
        cap = f"⚔️ ПОБЕДА над {m_name}!\n🩸 HP: {p_hp}\n💰 +{m_reward} | 🌟 +{m_xp} XP{lvl_msg}\n\n🎲 Код боя: #{battle_id}"
        if img:
            await callback.message.answer_photo(photo=img, caption=cap, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔄 Напасть еще", callback_data=callback.data)], [InlineKeyboardButton(text="⬅️ Уйти", callback_data="main_menu")]]))
        else:
            await callback.message.answer(cap, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔄 Напасть еще", callback_data=callback.data)], [InlineKeyboardButton(text="⬅️ Уйти", callback_data="main_menu")]]))
    else:
        await apply_battle_result(user_id, 1, 0, 0)
        img = get_img_file("lose.jpg")
        cap = f"💀 ПОРАЖЕНИЕ от {m_name}.\nТы чудом выжил.\n\n🎲 Код боя: #{battle_id}"
        if img:
            await callback.message.answer_photo(photo=img, caption=cap, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="💊 Ползти в лагерь", callback_data="main_menu")]]))
        else:
            await callback.message.answer(cap, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="💊 Ползти в лагерь", callback_data="main_menu")]]))

# ================= ОБРАБОТКА СЛУЧАЙНЫХ СОБЫТИЙ ЛЕСА =================
@router.callback_query(F.data.startswith("evt_"))
async def handle_events_actions(callback: CallbackQuery):
    user_id = callback.from_user.id
    user_data = await get_user_data(user_id)
    if callback.data == "evt_open_chest":
        if random.random() < 0.5:
            await give_money_admin(user_id, 2500)
            await callback.message.edit_text("🔓 Вы открыли сундук! Внутри гора золота: +2,500 💰!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")]]))
        else:
            async with aiosqlite.connect('game.db') as db:
                await db.execute("UPDATE users SET hp = max(1, hp - 50) WHERE tg_id = ?", (user_id,))
                await db.commit()
            await callback.message.edit_text("💥 Ловушка! Сундук взорвался. Вы потеряли 50 HP!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")]]))
    elif callback.data == "evt_buy_sword":
        if user_data['gold'] >= 3000:
            status = await buy_item(user_id, 3000, "weapon", 100)
            if status == "success":
                await callback.message.edit_text("⚔️ Вы купили Экскалибур паладина! Сила атаки выросла на +100!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")]]))
            else:
                await callback.message.edit_text("🛑 У тебя уже есть пушка получше моей!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")]]))
        else:
            await callback.answer("❌ У тебя нет 3,000 💰!", show_alert=True)
    elif callback.data == "evt_pay_bandits":
        if user_data['gold'] >= 1000:
            async with aiosqlite.connect('game.db') as db:
                await db.execute("UPDATE users SET gold = gold - 1000 WHERE tg_id = ?", (user_id,))
                await db.commit()
            await callback.message.edit_text("💸 Вы откупились от разбойников за 1,000 💰.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")]]))
        else:
            await callback.answer("❌ Недостаточно золота!", show_alert=True)
    elif callback.data == "evt_fight_bandits":
        p_atk = 10 + user_data['weapon_atk'] + user_data['magic_atk']
        if p_atk >= 35:
            await apply_battle_result(user_id, max(1, user_data['hp'] - 30), 1500, 150)
            await callback.message.edit_text("⚔️ Вы раскидали разбойников!\n\nНаграда: +1,500 💰 и +150 XP!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")]]))
        else:
            async with aiosqlite.connect('game.db') as db:
                await db.execute("UPDATE users SET gold = max(0, gold - 1500), hp = 1 WHERE tg_id = ?", (user_id,))
                await db.commit()
            await callback.message.edit_text("💀 Бандиты обчистили карманы! Потеряно 1,500 💰, здоровье упало до 1 HP.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")]]))

# ================= КНОПКА ЛЕЧЕНИЯ И БИЗНЕСЫ =================
@router.callback_query(F.data == "heal")
async def quick_heal_btn(callback: CallbackQuery):
    status, max_hp = await quick_heal(callback.from_user.id)
    if status == "success": await callback.answer(f"✨ Здоровье восстановлено! ({max_hp} HP)", show_alert=True)
    elif status == "full_hp": await callback.answer("🛑 Ты полностью здоров!", show_alert=True)
    elif status == "no_gold": await callback.answer("❌ Нет 200 💰!", show_alert=True)

@router.callback_query(F.data == "business_menu")
async def business_menu(callback: CallbackQuery):
    try: await callback.message.delete()
    except: pass
    user_data = await get_user_data(callback.from_user.id)
    tier = user_data['business_tier']
    biz_names = {0: "отсутствует", 1: "Ларёк (1000💰/день)", 2: "Таверна (2500💰/день)", 3: "Золотая Шахта (5000💰/день)"}
    await callback.message.answer(
        f"🏢 Твой текущий бизнес: {biz_names.get(tier, 'отсутствует')}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="💸 СОБРАТЬ ПРИБЫЛЬ", callback_data="biz_collect")],
            [InlineKeyboardButton(text="Купить Ларёк — 5,000 💰", callback_data="buy_biz_1_5000")],
            [InlineKeyboardButton(text="Купить Таверну — 12,000 💰", callback_data="buy_biz_2_12000")],
            [InlineKeyboardButton(text="Купить Шахту — 20,000 💰", callback_data="buy_biz_3_20000")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu")]
        ])
    )

@router.callback_query(F.data.startswith("buy_biz_"))
async def buy_biz(callback: CallbackQuery):
    parts = callback.data.split("_")
    success = await buy_business(callback.from_user.id, int(parts[2]), int(parts[3]))
    if success:
        await callback.answer("✅ Бизнес куплен!", show_alert=True)
        await business_menu(callback)
    else:
        await callback.answer("❌ Недостаточно золота!", show_alert=True)

@router.callback_query(F.data == "biz_collect")
async def collect_biz(callback: CallbackQuery):
    status, result = await collect_business(callback.from_user.id)
    if status == "success": await callback.answer(f"💵 Собрано {result} золота!", show_alert=True)
    elif status == "wait": await callback.answer(f"⏳ Жди {result // 3600} ч. {(result % 3600) // 60} мин.", show_alert=True)
    elif status == "no_biz": await callback.answer("❌ У тебя еще нет бизнеса!", show_alert=True)

# ================= ЛИДЕРБОРДЫ И ЧИТЫ =================
@router.message(Command("top"))
async def show_top(message: Message):
    top = await get_top_players()
    text = "🏆 ТОП-5 ГЛАДИАТОРОВ:\n"
    for i, user in enumerate(top, 1):
        text += f"{i}. ID: {user['tg_id']} — {user['pvp_rating']} ⚔️\n"
    await message.answer(text)

@router.message(Command("cheat"))
async def admin_cheat(message: Message):
    if message.from_user.id == 8149338939:
        await give_money_admin(message.from_user.id, 1000000)
        await message.answer("👨‍💻 Выдан 1,000,000 золота!")

# ================= ОСТАЛЬНЫЕ НАВИГАЦИОННЫЕ КНОПКИ =================
@router.callback_query(F.data == "farm")
async def farm_inline(callback: CallbackQuery):
    reward = await add_gold(callback.from_user.id)
    await update_quest(callback.from_user.id, 'farm', 1)
    await callback.answer(f"Ты получил {reward} золота!")

@router.callback_query(F.data == "main_menu")
async def back_to_main(callback: CallbackQuery):
    try: await callback.message.delete()
    except: pass
    img = get_img_file("menu.jpg")
    if img:
        await callback.message.answer_photo(photo=img, caption="Главное меню:", reply_markup=main_kb())
    else:
        await callback.message.answer("Главное меню:", reply_markup=main_kb())