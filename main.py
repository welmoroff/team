import sqlite3
import asyncio
import logging
import datetime
import sys
import os
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram import F

# Проверка на уже запущенный процесс
def check_running_process():
    if os.name == 'nt':  # Windows
        import subprocess
        try:
            output = subprocess.check_output('tasklist /fi "imagename eq python.exe" /fo csv', shell=True).decode()
            count = output.count('main.py')
            return count > 1
        except:
            return False
    else:  # Linux/Mac
        import subprocess
        try:
            result = subprocess.run(['pgrep', '-f', 'main.py'], capture_output=True, text=True)
            processes = result.stdout.strip().split('\n')
            return len([p for p in processes if p]) > 1
        except:
            return False

if check_running_process():
    print("❌ Бот уже запущен! Останавливаю текущий экземпляр.")
    sys.exit(1)

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# __________________________Данные бота__________________________
admin_id = 8170713228
token = "8332949947:AAGZQ9TFHtfDOrhuD1C0_Nnbo6-SX9DoVOg"
chat_link = "https://t.me/+SgINIz6rXaVhNTk0"
support_username = "@xBlant"
team_channel_link = "https://t.me/+_ztg3rWCvJk5ZGNk"  # Ссылка на канал команды

bot = Bot(token=token)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# __________________________Вопросы__________________________
question_1 = "Как узнали о тиме?"
question_2 = "Сколько времени готовы уделять работе?"
question_3 = "Был ли у вас опыт в похожем проекте?"

admin_question_1 = "Как узнал"
admin_question_2 = "Сколько готов уделять времени"
admin_question_3 = "Был ли опыт"

# __________________________Действие с БД__________________________
class Database:
    def __init__(self, db_file):
        self.connection = sqlite3.connect(db_file, check_same_thread=False)
        self.cursor = self.connection.cursor()
        self._create_tables()
        self._migrate_tables()
        print("The database is connected successfully")

    def _create_tables(self):
        """Создание основных таблиц"""
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS user (
                user_id INTEGER PRIMARY KEY,
                answer1 TEXT,
                answer2 TEXT,
                answer3 TEXT,
                username TEXT,
                worker_nickname TEXT,
                application_status TEXT DEFAULT 'pending'
            )
        ''')
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS client (
                user_id INTEGER PRIMARY KEY,
                join_date TEXT,
                total_paid REAL DEFAULT 0,
                completed_orders INTEGER DEFAULT 0,
                average_profit REAL DEFAULT 0,
                streak_days INTEGER DEFAULT 0,
                last_activity_date TEXT,
                worker_nickname TEXT
            )
        ''')
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS withdrawal_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                amount REAL,
                wallet_address TEXT,
                deal_code TEXT,
                mammoth_username TEXT,
                status TEXT DEFAULT 'pending',
                created_date TEXT,
                admin_message_id INTEGER,
                FOREIGN KEY (user_id) REFERENCES client (user_id)
            )
        ''')
        self.connection.commit()

    def _migrate_tables(self):
        """Добавление недостающих колонок в существующие таблицы"""
        try:
            # Проверяем наличие колонки application_status в user
            self.cursor.execute("PRAGMA table_info(user)")
            user_columns = [column[1] for column in self.cursor.fetchall()]
            
            if 'application_status' not in user_columns:
                print("Добавляем колонку application_status в таблицу user...")
                self.cursor.execute("ALTER TABLE user ADD COLUMN application_status TEXT DEFAULT 'pending'")
            
            # Проверяем наличие колонки mammoth_username в withdrawal_requests
            self.cursor.execute("PRAGMA table_info(withdrawal_requests)")
            columns = [column[1] for column in self.cursor.fetchall()]
            
            if 'mammoth_username' not in columns:
                print("Добавляем колонку mammoth_username в таблицу withdrawal_requests...")
                self.cursor.execute("ALTER TABLE withdrawal_requests ADD COLUMN mammoth_username TEXT")
            
            if 'deal_code' not in columns:
                print("Добавляем колонку deal_code в таблицу withdrawal_requests...")
                self.cursor.execute("ALTER TABLE withdrawal_requests ADD COLUMN deal_code TEXT")
            
            if 'admin_message_id' not in columns:
                print("Добавляем колонку admin_message_id в таблицу withdrawal_requests...")
                self.cursor.execute("ALTER TABLE withdrawal_requests ADD COLUMN admin_message_id INTEGER")
            
            # Проверяем наличие других колонок в client
            self.cursor.execute("PRAGMA table_info(client)")
            client_columns = [column[1] for column in self.cursor.fetchall()]
            
            needed_columns = ['join_date', 'total_paid', 'completed_orders', 'average_profit', 'streak_days', 'last_activity_date', 'worker_nickname']
            for column in needed_columns:
                if column not in client_columns:
                    print(f"Добавляем колонку {column} в таблицу client...")
                    if column == 'join_date' or column == 'last_activity_date' or column == 'worker_nickname':
                        self.cursor.execute(f"ALTER TABLE client ADD COLUMN {column} TEXT")
                    else:
                        self.cursor.execute(f"ALTER TABLE client ADD COLUMN {column} REAL DEFAULT 0")
            
            # Проверяем наличие колонки worker_nickname в user
            self.cursor.execute("PRAGMA table_info(user)")
            user_columns = [column[1] for column in self.cursor.fetchall()]
            
            if 'worker_nickname' not in user_columns:
                print("Добавляем колонку worker_nickname в таблицу user...")
                self.cursor.execute("ALTER TABLE user ADD COLUMN worker_nickname TEXT")
            
            # Удаляем старую таблицу deal_screenshots если существует
            self.cursor.execute("DROP TABLE IF EXISTS deal_screenshots")
            
            self.connection.commit()
            print("Миграция базы данных завершена")
            
        except Exception as e:
            print(f"Ошибка при миграции базы данных: {e}")

    def add_user(self, ID, username):
        with self.connection:
            try:
                self.cursor.execute("INSERT INTO 'user' (user_id, username) VALUES (?, ?)", (ID, username))
            except Exception as e:
                print(f"Error adding user: {e}")

    def add_client(self, ID):
        with self.connection:
            try:
                join_date = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
                self.cursor.execute("INSERT INTO 'client' (user_id, join_date, last_activity_date) VALUES (?, ?, ?)", 
                                  (ID, join_date, join_date))
            except Exception as e:
                print(f"Error adding client: {e}")

    def update_user_data(self, ID, a1, a2, a3):
        with self.connection:
            self.cursor.execute("UPDATE 'user' SET answer1 = ?, answer2 = ?, answer3 = ? WHERE user_id = ?", (a1, a2, a3, ID))

    def update_worker_nickname(self, ID, nickname):
        with self.connection:
            self.cursor.execute("UPDATE 'user' SET worker_nickname = ? WHERE user_id = ?", (nickname, ID))
            self.cursor.execute("UPDATE 'client' SET worker_nickname = ? WHERE user_id = ?", (nickname, ID))

    def get_user_data(self, ID):
        with self.connection:
            result = self.cursor.execute("SELECT * FROM 'user' WHERE user_id = ?", (ID,)).fetchall()
            return result[0] if result else None

    def get_client_stats(self, ID):
        with self.connection:
            result = self.cursor.execute("SELECT * FROM 'client' WHERE user_id = ?", (ID,)).fetchall()
            return result[0] if result else None

    def get_top_workers(self, limit=10):
        with self.connection:
            return self.cursor.execute(
                "SELECT user_id, worker_nickname, total_paid, completed_orders FROM 'client' WHERE worker_nickname IS NOT NULL ORDER BY total_paid DESC LIMIT ?", 
                (limit,)
            ).fetchall()

    def delete_zayavka(self, ID):
        with self.connection:
            return self.cursor.execute("DELETE FROM 'user' WHERE user_id = ?", (ID,))

    def client_exists(self, ID):
        with self.connection:
            result = self.cursor.execute("SELECT * FROM 'user' WHERE user_id = ?", (ID,)).fetchall()
            return bool(len(result))

    def confirmed_user(self, ID):
        with self.connection:
            result = self.cursor.execute("SELECT * FROM 'client' WHERE user_id = ?", (ID,)).fetchall()
            return bool(len(result))

    def update_client_stats(self, ID, total_paid=None, completed_orders=None, average_profit=None):
        with self.connection:
            update_query = "UPDATE 'client' SET "
            params = []
            
            if total_paid is not None:
                update_query += "total_paid = ?, "
                params.append(total_paid)
            if completed_orders is not None:
                update_query += "completed_orders = ?, "
                params.append(completed_orders)
            if average_profit is not None:
                update_query += "average_profit = ?, "
                params.append(average_profit)
            
            # Обновляем дату последней активности
            update_query += "last_activity_date = ? "
            params.append(datetime.datetime.now().strftime("%d.%m.%Y %H:%M"))
            
            update_query += "WHERE user_id = ?"
            params.append(ID)
            
            self.cursor.execute(update_query, params)

    def create_withdrawal_request(self, user_id, amount, wallet_address, deal_code, mammoth_username):
        with self.connection:
            created_date = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
            self.cursor.execute(
                "INSERT INTO 'withdrawal_requests' (user_id, amount, wallet_address, deal_code, mammoth_username, created_date) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, amount, wallet_address, deal_code, mammoth_username, created_date)
            )
            return self.cursor.lastrowid

    def update_withdrawal_admin_message(self, request_id, message_id):
        with self.connection:
            self.cursor.execute(
                "UPDATE 'withdrawal_requests' SET admin_message_id = ? WHERE id = ?",
                (message_id, request_id)
            )

    def get_withdrawal_requests(self, user_id=None):
        with self.connection:
            if user_id:
                return self.cursor.execute(
                    "SELECT * FROM 'withdrawal_requests' WHERE user_id = ? ORDER BY created_date DESC", 
                    (user_id,)
                ).fetchall()
            else:
                return self.cursor.execute(
                    "SELECT * FROM 'withdrawal_requests' ORDER BY created_date DESC"
                ).fetchall()

    def get_withdrawal_request(self, request_id):
        with self.connection:
            result = self.cursor.execute(
                "SELECT * FROM 'withdrawal_requests' WHERE id = ?", 
                (request_id,)
            ).fetchall()
            return result[0] if result else None

    def update_withdrawal_status(self, request_id, status):
        with self.connection:
            self.cursor.execute(
                "UPDATE 'withdrawal_requests' SET status = ? WHERE id = ?",
                (status, request_id)
            )

    def update_client_payment(self, user_id, amount):
        with self.connection:
            # Получаем текущие данные
            client_data = self.get_client_stats(user_id)
            if client_data:
                current_total = client_data[2] if client_data[2] is not None else 0
                current_orders = client_data[3] if client_data[3] is not None else 0
                
                new_total_paid = current_total + amount
                new_completed_orders = current_orders + 1
                new_average_profit = new_total_paid / new_completed_orders if new_completed_orders > 0 else 0
                
                self.cursor.execute(
                    "UPDATE 'client' SET total_paid = ?, completed_orders = ?, average_profit = ? WHERE user_id = ?",
                    (new_total_paid, new_completed_orders, new_average_profit, user_id)
                )

    def get_pending_applications(self):
        with self.connection:
            return self.cursor.execute(
                "SELECT * FROM 'user' WHERE application_status = 'pending' ORDER BY user_id"
            ).fetchall()

    def update_application_status(self, user_id, status):
        with self.connection:
            self.cursor.execute(
                "UPDATE 'user' SET application_status = ? WHERE user_id = ?",
                (status, user_id)
            )
            if status == 'approved':
                self.add_client(user_id)

    def get_all_users(self):
        """Получить всех пользователей бота"""
        with self.connection:
            # Получаем всех пользователей из таблицы user
            users = self.cursor.execute("SELECT user_id FROM 'user'").fetchall()
            # Получаем всех клиентов из таблицы client
            clients = self.cursor.execute("SELECT user_id FROM 'client'").fetchall()
            
            # Объединяем и убираем дубликаты
            all_user_ids = set()
            for user in users:
                all_user_ids.add(user[0])
            for client in clients:
                all_user_ids.add(client[0])
                
            return list(all_user_ids)

# __________________________Кнопки__________________________
def get_main_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text='Подать заявку', callback_data='start_answer')
    return builder.as_markup()

def get_send_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="Отправить💬", callback_data="send")
    builder.button(text="Заполнить заново", callback_data='application')
    builder.adjust(2)
    return builder.as_markup()

def get_admin_menu(request_id):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Одобрить выплату", callback_data=f"approve_payment_{request_id}")
    builder.button(text="❌ Отклонить выплату", callback_data=f"reject_payment_{request_id}")
    builder.adjust(1)
    return builder.as_markup()

def get_worker_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Статистика", callback_data="worker_stats")
    builder.button(text="💸 Создать заявку на вывод", callback_data="create_withdrawal")
    builder.button(text="📋 Мои заявки", callback_data="my_requests")
    builder.button(text="🏆 ТОП воркеров", callback_data="top_workers")
    builder.button(text="👤 Мой ник", callback_data="set_nickname")
    builder.button(text="❓ FAQ", callback_data="worker_faq")
    builder.button(text="📞 Поддержка", url=f"https://t.me/{support_username[1:]}")
    builder.button(text="📢 Канал команды", url=team_channel_link)
    builder.adjust(1)
    return builder.as_markup()

def get_back_to_worker_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Назад в меню", callback_data="back_to_worker")
    return builder.as_markup()

def get_cancel_withdrawal_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отменить создание заявки", callback_data="cancel_withdrawal")
    return builder.as_markup()

def get_cancel_nickname_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отменить", callback_data="back_to_worker")
    return builder.as_markup()

def get_application_admin_menu(user_id):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Принять в команду", callback_data=f"accept_application_{user_id}")
    builder.button(text="❌ Отклонить заявку", callback_data=f"reject_application_{user_id}")
    builder.adjust(1)
    return builder.as_markup()

def get_admin_main_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="📋 Просмотреть заявки", callback_data="view_applications")
    builder.button(text="📊 Статистика бота", callback_data="admin_stats")
    builder.button(text="📢 Сделать рассылку", callback_data="broadcast_menu")
    builder.adjust(1)
    return builder.as_markup()

def get_broadcast_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="📝 Текстовая рассылка", callback_data="broadcast_text")
    builder.button(text="🖼️ Рассылка с фото", callback_data="broadcast_photo")
    builder.button(text="🔙 Назад", callback_data="back_to_admin")
    builder.adjust(1)
    return builder.as_markup()

def get_cancel_broadcast_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отменить рассылку", callback_data="cancel_broadcast")
    return builder.as_markup()

def get_channel_invite_keyboard():
    """Клавиатура с приглашением в канал команды"""
    builder = InlineKeyboardBuilder()
    builder.button(text="📢 Присоединиться к каналу команды", url=team_channel_link)
    builder.button(text="👷 Открыть меню воркера", callback_data="back_to_worker")
    builder.adjust(1)
    return builder.as_markup()

# __________________________Подключаем БД__________________________
db = Database("data.db")

class GetAnswer(StatesGroup):
    answer1 = State()
    answer2 = State()
    answer3 = State()

class WithdrawalStates(StatesGroup):
    waiting_for_deal_code = State()
    waiting_for_amount = State()
    waiting_for_wallet = State()
    waiting_for_mammoth_username = State()

class NicknameStates(StatesGroup):
    waiting_for_nickname = State()

class BroadcastStates(StatesGroup):
    waiting_for_text = State()
    waiting_for_photo = State()
    waiting_for_caption = State()

# __________________________Обработчики__________________________
@dp.message(Command("start"))
async def command_start(message: types.Message):
    if message.from_user.id == admin_id:
        await show_admin_menu(message)
        return
        
    if message.from_user.username is not None:
        if db.confirmed_user(message.from_user.id):
            await show_worker_menu(message.from_user.id, message)
        else:
            if db.client_exists(message.from_user.id):
                user_data = db.get_user_data(message.from_user.id)
                if user_data and user_data[6] == 'pending':
                    await message.answer("⏳ Ваша заявка находится на рассмотрении. Ожидайте решения администратора.")
                elif user_data and user_data[6] == 'rejected':
                    await message.answer("❌ Ваша заявка была отклонена. Вы можете подать заявку снова.", reply_markup=get_main_menu())
                else:
                    await message.answer("Вы уже подавали заявку в Flared Team ❌")
            else:
                await message.answer(
                    "⭐️Добро пожаловать⭐️\n \n💫Прием заявок в Flared Team💫 \n \n✅Подавай заявку✅",
                    reply_markup=get_main_menu()
                )
    else:
        await message.answer("У вас не установлен <b>username</b>(имя пользователя)\n\nУстановите его и напишите /start", parse_mode="HTML")

@dp.message(Command("ivandanilivan"))
async def admin_command(message: types.Message):
    if message.from_user.id == admin_id:
        await show_admin_menu(message)
    else:
        await message.answer("❌ Нет доступа к админ-панели.")

async def show_admin_menu(message_or_call):
    """Показывает админское меню"""
    text = (
        "👑 <b>Админ-панель Flared Team</b>\n\n"
        "Выберите действие:"
    )
    
    if isinstance(message_or_call, types.Message):
        await message_or_call.answer(text, parse_mode="HTML", reply_markup=get_admin_main_menu())
    else:
        await message_or_call.message.edit_text(text, parse_mode="HTML", reply_markup=get_admin_main_menu())

@dp.callback_query(F.data == "admin_stats")
async def show_admin_stats(call: types.CallbackQuery):
    if call.from_user.id != admin_id:
        await call.answer("❌ Нет доступа")
        return
    
    pending_apps = len(db.get_pending_applications())
    total_workers = len(db.get_top_workers(1000))
    total_withdrawals = len(db.get_withdrawal_requests())
    total_users = len(db.get_all_users())
    
    stats_text = (
        f"📊 <b>Статистика бота</b>\n\n"
        f"⏳ Заявок на рассмотрении: {pending_apps}\n"
        f"👥 Всего воркеров: {total_workers}\n"
        f"👤 Всего пользователей: {total_users}\n"
        f"💸 Всего заявок на вывод: {total_withdrawals}\n"
        f"🏆 Топ воркеров: {min(10, total_workers)}"
    )
    
    await call.message.edit_text(stats_text, parse_mode="HTML", reply_markup=get_admin_main_menu())
    await call.answer()

@dp.callback_query(F.data == "broadcast_menu")
async def broadcast_menu(call: types.CallbackQuery):
    if call.from_user.id != admin_id:
        await call.answer("❌ Нет доступа")
        return
    
    total_users = len(db.get_all_users())
    
    await call.message.edit_text(
        f"📢 <b>Рассылка сообщений</b>\n\n"
        f"Всего пользователей: <b>{total_users}</b>\n\n"
        f"Выберите тип рассылки:",
        parse_mode="HTML",
        reply_markup=get_broadcast_menu()
    )
    await call.answer()

@dp.callback_query(F.data == "broadcast_text")
async def broadcast_text_start(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != admin_id:
        await call.answer("❌ Нет доступа")
        return
    
    await call.message.answer(
        "📝 <b>Текстовая рассылка</b>\n\n"
        "Введите текст сообщения для рассылки:",
        parse_mode="HTML",
        reply_markup=get_cancel_broadcast_menu()
    )
    await state.set_state(BroadcastStates.waiting_for_text)
    await call.answer()

@dp.callback_query(F.data == "broadcast_photo")
async def broadcast_photo_start(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != admin_id:
        await call.answer("❌ Нет доступа")
        return
    
    await call.message.answer(
        "🖼️ <b>Рассылка с фото</b>\n\n"
        "Отправьте фото для рассылки:",
        parse_mode="HTML",
        reply_markup=get_cancel_broadcast_menu()
    )
    await state.set_state(BroadcastStates.waiting_for_photo)
    await call.answer()

@dp.callback_query(F.data == "cancel_broadcast")
async def cancel_broadcast(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != admin_id:
        await call.answer("❌ Нет доступа")
        return
    
    await state.clear()
    await call.message.answer(
        "❌ <b>Рассылка отменена</b>",
        parse_mode="HTML",
        reply_markup=get_admin_main_menu()
    )
    await call.answer()

@dp.message(BroadcastStates.waiting_for_text)
async def process_broadcast_text(message: types.Message, state: FSMContext):
    if message.from_user.id != admin_id:
        return
    
    text = message.text
    total_users = len(db.get_all_users())
    
    # Сохраняем текст в состоянии
    await state.update_data(broadcast_text=text)
    
    # Показываем предпросмотр и запрашиваем подтверждение
    preview_text = (
        f"📝 <b>Предпросмотр рассылки</b>\n\n"
        f"{text}\n\n"
        f"📊 Будет отправлено: <b>{total_users}</b> пользователям\n\n"
        f"<b>Подтвердите отправку:</b>"
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Отправить", callback_data="confirm_broadcast_text")
    builder.button(text="❌ Отменить", callback_data="cancel_broadcast")
    builder.adjust(2)
    
    await message.answer(preview_text, parse_mode="HTML", reply_markup=builder.as_markup())

@dp.message(BroadcastStates.waiting_for_photo)
async def process_broadcast_photo(message: types.Message, state: FSMContext):
    if message.from_user.id != admin_id:
        return
    
    if not message.photo:
        await message.answer("❌ Пожалуйста, отправьте фото. Попробуйте еще раз:")
        return
    
    # Сохраняем file_id фото в состоянии
    photo_file_id = message.photo[-1].file_id
    await state.update_data(photo_file_id=photo_file_id)
    
    await message.answer(
        "📝 Теперь введите текст для подписи к фото (или отправьте '-' если подпись не нужна):",
        reply_markup=get_cancel_broadcast_menu()
    )
    await state.set_state(BroadcastStates.waiting_for_caption)

@dp.message(BroadcastStates.waiting_for_caption)
async def process_broadcast_caption(message: types.Message, state: FSMContext):
    if message.from_user.id != admin_id:
        return
    
    caption = message.text
    if caption == '-':
        caption = ""
    
    total_users = len(db.get_all_users())
    
    # Сохраняем подпись в состоянии
    await state.update_data(caption=caption)
    
    # Показываем предпросмотр
    data = await state.get_data()
    photo_file_id = data['photo_file_id']
    
    preview_text = (
        f"🖼️ <b>Предпросмотр рассылки с фото</b>\n\n"
        f"📊 Будет отправлено: <b>{total_users}</b> пользователям\n\n"
        f"<b>Подпись:</b>\n{caption if caption else 'Без подписи'}\n\n"
        f"<b>Подтвердите отправку:</b>"
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Отправить", callback_data="confirm_broadcast_photo")
    builder.button(text="❌ Отменить", callback_data="cancel_broadcast")
    builder.adjust(2)
    
    await message.answer_photo(
        photo_file_id,
        caption=preview_text,
        parse_mode="HTML",
        reply_markup=builder.as_markup()
    )

@dp.callback_query(F.data == "confirm_broadcast_text")
async def confirm_broadcast_text(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != admin_id:
        await call.answer("❌ Нет доступа")
        return
    
    data = await state.get_data()
    text = data['broadcast_text']
    users = db.get_all_users()
    
    status_message = await call.message.answer(
        f"🔄 <b>Начинаю рассылку...</b>\n\n"
        f"Пользователей: <b>{len(users)}</b>\n"
        f"Статус: <b>0/{len(users)}</b>",
        parse_mode="HTML"
    )
    
    success_count = 0
    fail_count = 0
    
    for i, user_id in enumerate(users, 1):
        try:
            await bot.send_message(user_id, text, parse_mode="HTML")
            success_count += 1
        except Exception as e:
            print(f"Ошибка отправки пользователю {user_id}: {e}")
            fail_count += 1
        
        # Обновляем статус каждые 10 отправок
        if i % 10 == 0 or i == len(users):
            try:
                await status_message.edit_text(
                    f"🔄 <b>Рассылка в процессе...</b>\n\n"
                    f"Пользователей: <b>{len(users)}</b>\n"
                    f"Статус: <b>{i}/{len(users)}</b>\n"
                    f"✅ Успешно: <b>{success_count}</b>\n"
                    f"❌ Ошибок: <b>{fail_count}</b>",
                    parse_mode="HTML"
                )
            except Exception as e:
                print(f"Ошибка обновления статуса: {e}")
    
    await state.clear()
    
    result_text = (
        f"✅ <b>Рассылка завершена!</b>\n\n"
        f"📊 Итоги:\n"
        f"• Всего пользователей: <b>{len(users)}</b>\n"
        f"• ✅ Успешно отправлено: <b>{success_count}</b>\n"
        f"• ❌ Ошибок: <b>{fail_count}</b>"
    )
    
    await call.message.answer(result_text, parse_mode="HTML", reply_markup=get_admin_main_menu())
    await call.answer()

@dp.callback_query(F.data == "confirm_broadcast_photo")
async def confirm_broadcast_photo(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != admin_id:
        await call.answer("❌ Нет доступа")
        return
    
    data = await state.get_data()
    photo_file_id = data['photo_file_id']
    caption = data.get('caption', '')
    users = db.get_all_users()
    
    status_message = await call.message.answer(
        f"🔄 <b>Начинаю рассылку с фото...</b>\n\n"
        f"Пользователей: <b>{len(users)}</b>\n"
        f"Статус: <b>0/{len(users)}</b>",
        parse_mode="HTML"
    )
    
    success_count = 0
    fail_count = 0
    
    for i, user_id in enumerate(users, 1):
        try:
            await bot.send_photo(user_id, photo_file_id, caption=caption, parse_mode="HTML")
            success_count += 1
        except Exception as e:
            print(f"Ошибка отправки пользователю {user_id}: {e}")
            fail_count += 1
        
        # Обновляем статус каждые 10 отправок
        if i % 10 == 0 or i == len(users):
            try:
                await status_message.edit_text(
                    f"🔄 <b>Рассылка в процессе...</b>\n\n"
                    f"Пользователей: <b>{len(users)}</b>\n"
                    f"Статус: <b>{i}/{len(users)}</b>\n"
                    f"✅ Успешно: <b>{success_count}</b>\n"
                    f"❌ Ошибок: <b>{fail_count}</b>",
                    parse_mode="HTML"
                )
            except Exception as e:
                print(f"Ошибка обновления статуса: {e}")
    
    await state.clear()
    
    result_text = (
        f"✅ <b>Рассылка с фото завершена!</b>\n\n"
        f"📊 Итоги:\n"
        f"• Всего пользователей: <b>{len(users)}</b>\n"
        f"• ✅ Успешно отправлено: <b>{success_count}</b>\n"
        f"• ❌ Ошибок: <b>{fail_count}</b>"
    )
    
    await call.message.answer(result_text, parse_mode="HTML", reply_markup=get_admin_main_menu())
    await call.answer()

@dp.callback_query(F.data == "view_applications")
async def view_applications(call: types.CallbackQuery):
    if call.from_user.id != admin_id:
        await call.answer("❌ Нет доступа")
        return
    
    applications = db.get_pending_applications()
    
    if not applications:
        await call.message.edit_text(
            "📋 <b>Заявки на вступление</b>\n\n"
            "Нет заявок на рассмотрении.",
            parse_mode="HTML",
            reply_markup=get_admin_main_menu()
        )
    else:
        app_text = "📋 <b>Заявки на вступление</b>\n\n"
        
        for i, app in enumerate(applications, 1):
            app_text += (
                f"{i}. 👤 <b>ID:</b> {app[0]}\n"
                f"   📛 <b>Username:</b> @{app[4] if app[4] else 'нет'}\n"
                f"   {admin_question_1}: {app[1]}\n"
                f"   {admin_question_2}: {app[2]}\n"
                f"   {admin_question_3}: {app[3]}\n\n"
            )
        
        if applications:
            first_app = applications[0]
            keyboard = InlineKeyboardBuilder()
            keyboard.button(text="✅ Принять", callback_data=f"accept_application_{first_app[0]}")
            keyboard.button(text="❌ Отклонить", callback_data=f"reject_application_{first_app[0]}")
            keyboard.button(text="🔙 Назад", callback_data="back_to_admin")
            keyboard.adjust(2)
            
            await call.message.edit_text(app_text, parse_mode="HTML", reply_markup=keyboard.as_markup())
        else:
            await call.message.edit_text(app_text, parse_mode="HTML", reply_markup=get_admin_main_menu())
    
    await call.answer()

@dp.callback_query(F.data.startswith("accept_application_"))
async def accept_application(call: types.CallbackQuery):
    if call.from_user.id != admin_id:
        await call.answer("❌ Нет доступа")
        return
    
    user_id = int(call.data.split("_")[2])
    
    # Обновляем статус заявки
    db.update_application_status(user_id, "approved")
    
    # Уведомляем пользователя с приглашением в канал
    try:
        await bot.send_message(
            user_id,
            "🎉 <b>Поздравляем! Ваша заявка в Flared Team одобрена!</b>\n\n"
            "💫 <b>Добро пожаловать в команду!</b>\n\n"
            "📋 <b>Что теперь доступно:</b>\n"
            "• Меню воркера (/worker)\n"
            "• Создание заявок на вывод\n"
            "• Статистика и ТОП воркеров\n"
            "• Поддержка и помощь\n\n"
            "📢 <b>Обязательно присоединяйтесь к нашему каналу команды!</b>\n"
            "Здесь вся актуальная информация, новости и общение с командой!",
            parse_mode="HTML",
            reply_markup=get_channel_invite_keyboard()
        )
        
    except Exception as e:
        print(f"Ошибка уведомления пользователя: {e}")
    
    await call.message.edit_text(
        f"✅ <b>Заявка пользователя {user_id} принята</b>\n\n"
        f"Пользователь получил приветственное сообщение с приглашением в канал команды.",
        parse_mode="HTML",
        reply_markup=get_admin_main_menu()
    )
    await call.answer()

@dp.callback_query(F.data.startswith("reject_application_"))
async def reject_application(call: types.CallbackQuery):
    if call.from_user.id != admin_id:
        await call.answer("❌ Нет доступа")
        return
    
    user_id = int(call.data.split("_")[2])
    
    db.update_application_status(user_id, "rejected")
    
    try:
        await bot.send_message(
            user_id,
            "❌ <b>Ваша заявка в Flared Team отклонена</b>\n\n"
            "К сожалению, в данный момент мы не можем принять вас в команду.\n\n"
            "Вы можете подать заявку снова через некоторое время.",
            parse_mode="HTML"
        )
    except Exception as e:
        print(f"Ошибка уведомления пользователя: {e}")
    
    await call.message.edit_text(
        f"❌ <b>Заявка пользователя {user_id} отклонена</b>\n\n"
        f"Пользователь уведомлен о решении.",
        parse_mode="HTML",
        reply_markup=get_admin_main_menu()
    )
    await call.answer()

@dp.callback_query(F.data == "back_to_admin")
async def back_to_admin(call: types.CallbackQuery):
    if call.from_user.id == admin_id:
        await show_admin_menu(call)
    await call.answer()

@dp.message(Command("worker"))
async def worker_command(message: types.Message):
    if db.confirmed_user(message.from_user.id):
        await show_worker_menu(message.from_user.id, message)
    else:
        await message.answer("❌ У вас нет доступа к меню воркера.")

async def show_worker_menu(user_id, message_or_call):
    """Показывает меню воркера"""
    if isinstance(message_or_call, types.Message):
        await message_or_call.answer(
            "👷 <b>Меню воркера Flared Team</b>", 
            parse_mode="HTML", 
            reply_markup=get_worker_menu()
        )
    else:
        await message_or_call.message.edit_text(
            "👷 <b>Меню воркера Flared Team</b>", 
            parse_mode="HTML", 
            reply_markup=get_worker_menu()
        )

@dp.callback_query(F.data == "back_to_worker")
async def back_to_worker(call: types.CallbackQuery):
    await show_worker_menu(call.from_user.id, call)

@dp.callback_query(F.data == "cancel_withdrawal")
async def cancel_withdrawal(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await show_worker_menu(call.from_user.id, call)
    await call.answer("❌ Создание заявки отменено")

@dp.callback_query(F.data == "worker_stats")
async def show_worker_stats(call: types.CallbackQuery):
    stats = db.get_client_stats(call.from_user.id)
    if stats:
        user_data = db.get_user_data(call.from_user.id)
        username = user_data[4] if user_data else "Неизвестно"
        nickname = user_data[5] if user_data and user_data[5] else "Не установлен"
        
        total_paid = stats[2] if stats[2] is not None else 0
        remaining = max(0, 10 - total_paid)
        
        stats_text = (
            f"<b>👤 Профиль воркера</b>\n\n"
            f"Юзер: @{username}\n"
            f"Ник: <b>{nickname}</b>\n"
            f"ID: {call.from_user.id}\n"
            f"Стартовал: {stats[1]}\n"
            f"Выплачено всего: {total_paid:.2f} TON\n"
            f"Оплаченных заявок: {stats[3] if stats[3] is not None else 0}\n"
            f"Средний профит: {stats[4]:.2f if stats[4] is not None else 0:.2f} TON\n\n"
            f"<b>🎯 До следующей цели:</b>\n"
            f"10 TON {min(100, int((total_paid/10)*100))}% осталось {remaining:.2f} TON\n\n"
            f"<b>🏆 Бейджи</b>\n"
            f"Big Hit — —\n"
            f"Streak — {stats[5] if stats[5] is not None else 0} дней\n\n"
            f"<i>Успех любит дисциплину — вперёд!</i>"
        )
        
        await call.message.edit_text(stats_text, parse_mode="HTML", reply_markup=get_back_to_worker_menu())
    await call.answer()

@dp.callback_query(F.data == "set_nickname")
async def set_nickname_start(call: types.CallbackQuery, state: FSMContext):
    await call.message.edit_text(
        "👤 <b>Установка ника</b>\n\n"
        "Введите ваш ник для отображения в ТОПе воркеров:",
        parse_mode="HTML",
        reply_markup=get_cancel_nickname_menu()
    )
    await state.set_state(NicknameStates.waiting_for_nickname)
    await call.answer()

@dp.message(NicknameStates.waiting_for_nickname)
async def process_nickname(message: types.Message, state: FSMContext):
    nickname = message.text.strip()
    
    if len(nickname) < 2 or len(nickname) > 20:
        await message.answer("❌ Ник должен быть от 2 до 20 символов. Попробуйте еще раз:")
        return
    
    db.update_worker_nickname(message.from_user.id, nickname)
    
    await message.answer(
        f"✅ <b>Ник успешно установлен!</b>\n\n"
        f"Теперь в ТОПе вы будете отображаться как: <b>{nickname}</b>",
        parse_mode="HTML",
        reply_markup=get_worker_menu()
    )
    await state.clear()

@dp.callback_query(F.data == "top_workers")
async def show_top_workers(call: types.CallbackQuery):
    top_workers = db.get_top_workers(10)
    
    if not top_workers:
        await call.message.edit_text(
            "🏆 <b>ТОП воркеров</b>\n\n"
            "Пока никто не установил ник или не получил выплаты.",
            parse_mode="HTML",
            reply_markup=get_back_to_worker_menu()
        )
    else:
        top_text = "🏆 <b>ТОП воркеров</b>\n\n"
        
        for i, worker in enumerate(top_workers, 1):
            medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
            nickname = worker[1] if worker[1] else "Без ника"
            total_paid = worker[2] if worker[2] is not None else 0
            completed_orders = worker[3] if worker[3] is not None else 0
            
            top_text += (
                f"{medal} <b>{nickname}</b>\n"
                f"   💰 {total_paid:.2f} TON | 📦 {completed_orders} заявок\n\n"
            )
        
        await call.message.edit_text(top_text, parse_mode="HTML", reply_markup=get_back_to_worker_menu())
    
    await call.answer()

@dp.callback_query(F.data == "create_withdrawal")
async def create_withdrawal_start(call: types.CallbackQuery, state: FSMContext):
    await call.message.edit_text(
        "💸 <b>Создание заявки на вывод</b>\n\n"
        "📝 Введите код сделки (например: <code>#abcd1234</code>):",
        parse_mode="HTML",
        reply_markup=get_cancel_withdrawal_menu()
    )
    await state.set_state(WithdrawalStates.waiting_for_deal_code)
    await call.answer()

@dp.message(WithdrawalStates.waiting_for_deal_code)
async def process_deal_code(message: types.Message, state: FSMContext):
    deal_code = message.text.strip()
    
    if not deal_code.startswith('#'):
        await message.answer("❌ Код сделки должен начинаться с <code>#</code>\n\nВведите код сделки еще раз:", parse_mode="HTML")
        return
    
    await state.update_data(deal_code=deal_code)
    await message.answer(
        f"📋 Код сделки: <b>{deal_code}</b>\n\n"
        "💎 Теперь введите сумму для вывода в TON:",
        parse_mode="HTML",
        reply_markup=get_cancel_withdrawal_menu()
    )
    await state.set_state(WithdrawalStates.waiting_for_amount)

@dp.message(WithdrawalStates.waiting_for_amount)
async def process_withdrawal_amount(message: types.Message, state: FSMContext):
    try:
        amount = float(message.text)
        if amount <= 0:
            await message.answer("❌ Сумма должна быть больше 0. Введите сумму еще раз:")
            return
        
        await state.update_data(amount=amount)
        await message.answer(
            f"💰 Сумма: <b>{amount:.2f} TON</b>\n\n"
            "🏦 Теперь введите адрес вашего TON кошелька:",
            parse_mode="HTML",
            reply_markup=get_cancel_withdrawal_menu()
        )
        await state.set_state(WithdrawalStates.waiting_for_wallet)
        
    except ValueError:
        await message.answer("❌ Неверный формат суммы. Введите число:")

@dp.message(WithdrawalStates.waiting_for_wallet)
async def process_withdrawal_wallet(message: types.Message, state: FSMContext):
    wallet_address = message.text.strip()
    
    if len(wallet_address) < 10:
        await message.answer("❌ Неверный формат кошелька. Введите корректный адрес TON кошелька:")
        return
    
    await state.update_data(wallet_address=wallet_address)
    
    await message.answer(
        f"🏦 Кошелек: <code>{wallet_address}</code>\n\n"
        "👤 Теперь введите юзернейм мамонта (например: <code>@username</code>):",
        parse_mode="HTML",
        reply_markup=get_cancel_withdrawal_menu()
    )
    await state.set_state(WithdrawalStates.waiting_for_mammoth_username)

@dp.message(WithdrawalStates.waiting_for_mammoth_username)
async def process_mammoth_username(message: types.Message, state: FSMContext):
    mammoth_username = message.text.strip()
    
    if not mammoth_username.startswith('@'):
        await message.answer("❌ Юзернейм мамонта должен начинаться с <code>@</code>\n\nВведите юзернейм еще раз:", parse_mode="HTML")
        return
    
    data = await state.get_data()
    
    request_id = db.create_withdrawal_request(
        message.from_user.id, 
        data['amount'], 
        data['wallet_address'],
        data['deal_code'],
        mammoth_username
    )
    
    try:
        user_data = db.get_user_data(message.from_user.id)
        username = user_data[4] if user_data else "Неизвестно"
        nickname = user_data[5] if user_data and user_data[5] else "Без ника"
        
        admin_message = await bot.send_message(
            admin_id,
            f"🔄 <b>Новая заявка на вывод #{request_id}</b>\n\n"
            f"👤 Воркер: @{username}\n"
            f"🏷️ Ник: <b>{nickname}</b>\n"
            f"📝 Код сделки: <b>{data['deal_code']}</b>\n"
            f"💎 Сумма: {data['amount']:.2f} TON\n"
            f"🏦 Кошелек: <code>{data['wallet_address']}</code>\n"
            f"🦣 Мамонт: <b>{mammoth_username}</b>\n"
            f"📅 Дата: {datetime.datetime.now().strftime('%d.%m.%Y %H:%M')}\n\n"
            f"👨‍💻 Поддержка: {support_username}",
            parse_mode="HTML",
            reply_markup=get_admin_menu(request_id)
        )
        db.update_withdrawal_admin_message(request_id, admin_message.message_id)
        
    except Exception as e:
        print(f"Ошибка уведомления админа: {e}")
    
    await message.answer(
        f"✅ <b>Заявка на вывод создана!</b>\n\n"
        f"📋 Номер заявки: <b>#{request_id}</b>\n"
        f"📝 Код сделки: <b>{data['deal_code']}</b>\n"
        f"💎 Сумма: <b>{data['amount']:.2f} TON</b>\n"
        f"🏦 Кошелек: <code>{data['wallet_address']}</code>\n"
        f"🦣 Мамонт: <b>{mammoth_username}</b>\n\n"
        f"⏳ Статус: <b>Ожидание обработки</b>",
        parse_mode="HTML",
        reply_markup=get_worker_menu()
    )
    await state.clear()

@dp.callback_query(F.data == "my_requests")
async def show_my_requests(call: types.CallbackQuery):
    requests = db.get_withdrawal_requests(call.from_user.id)
    
    if not requests:
        await call.message.edit_text(
            "📋 <b>Мои заявки на вывод</b>\n\n"
            "У вас нет созданных заявок на вывод.",
            parse_mode="HTML",
            reply_markup=get_back_to_worker_menu()
        )
    else:
        requests_text = "📋 <b>Мои заявки на вывод</b>\n\n"
        
        for req in requests:
            status_emoji = "✅" if req[6] == 'approved' else "❌" if req[6] == 'rejected' else "⏳"
            status_text = "Одобрена" if req[6] == 'approved' else "Отклонена" if req[6] == 'rejected' else "Ожидание"
            
            requests_text += (
                f"📋 Заявка <b>#{req[0]}</b>\n"
                f"💎 Сумма: <b>{req[2]:.2f} TON</b>\n"
                f"📝 Код: <b>{req[4]}</b>\n"
                f"🦣 Мамонт: <b>{req[5]}</b>\n"
                f"📅 Дата: {req[7]}\n"
                f"Статус: {status_emoji} <b>{status_text}</b>\n\n"
            )
        
        await call.message.edit_text(requests_text, parse_mode="HTML", reply_markup=get_back_to_worker_menu())
    
    await call.answer()

@dp.callback_query(F.data.startswith("approve_payment_"))
async def approve_payment(call: types.CallbackQuery):
    request_id = int(call.data.split("_")[2])
    request = db.get_withdrawal_request(request_id)
    
    if request:
        db.update_withdrawal_status(request_id, "approved")
        db.update_client_payment(request[1], request[2])
        
        try:
            await bot.send_message(
                request[1],
                f"✅ <b>Ваша заявка на вывод одобрена!</b>\n\n"
                f"📋 Номер заявки: <b>#{request_id}</b>\n"
                f"💎 Сумма: <b>{request[2]:.2f} TON</b>\n"
                f"🏦 Кошелек: <code>{request[3]}</code>\n\n"
                f"💰 Средства будут зачислены в ближайшее время.",
                parse_mode="HTML"
            )
        except Exception as e:
            print(f"Ошибка уведомления пользователя: {e}")
        
        await call.message.edit_text(
            f"✅ <b>Заявка #{request_id} одобрена</b>\n\n"
            f"Пользователь уведомлен о решении.",
            parse_mode="HTML"
        )
    else:
        await call.answer("❌ Заявка не найдена")
    
    await call.answer()

@dp.callback_query(F.data.startswith("reject_payment_"))
async def reject_payment(call: types.CallbackQuery):
    request_id = int(call.data.split("_")[2])
    request = db.get_withdrawal_request(request_id)
    
    if request:
        db.update_withdrawal_status(request_id, "rejected")
        
        try:
            await bot.send_message(
                request[1],
                f"❌ <b>Ваша заявка на вывод отклонена</b>\n\n"
                f"📋 Номер заявки: <b>#{request_id}</b>\n"
                f"💎 Сумма: <b>{request[2]:.2f} TON</b>\n\n"
                f"📞 Для выяснения причин обратитесь в поддержку: {support_username}",
                parse_mode="HTML"
            )
        except Exception as e:
            print(f"Ошибка уведомления пользователя: {e}")
        
        await call.message.edit_text(
            f"❌ <b>Заявка #{request_id} отклонена</b>\n\n"
            f"Пользователь уведомлен о решении.",
            parse_mode="HTML"
        )
    else:
        await call.answer("❌ Заявка не найдена")
    
    await call.answer()

@dp.callback_query(F.data == "application")
async def application(call: types.CallbackQuery, state: FSMContext):
    await call.message.edit_text(question_1)
    await state.set_state(GetAnswer.answer1)
    await call.answer()

@dp.callback_query(F.data == "start_answer")
async def start_answer(call: types.CallbackQuery, state: FSMContext):
    await call.message.edit_text(question_1)
    await state.set_state(GetAnswer.answer1)
    await call.answer()

@dp.message(GetAnswer.answer1)
async def answer1(message: types.Message, state: FSMContext):
    await state.update_data(answer1=message.text)
    await message.answer(question_2)
    await state.set_state(GetAnswer.answer2)

@dp.message(GetAnswer.answer2)
async def answer2(message: types.Message, state: FSMContext):
    await state.update_data(answer2=message.text)
    await message.answer(question_3)
    await state.set_state(GetAnswer.answer3)

@dp.message(GetAnswer.answer3)
async def answer3(message: types.Message, state: FSMContext):
    await state.update_data(answer3=message.text)
    data = await state.get_data()
    db.add_user(message.from_user.id, message.from_user.username)
    db.update_user_data(message.from_user.id, data['answer1'], data['answer2'], data['answer3'])
    await message.answer("Спасибо за ответы✅", reply_markup=get_send_menu())
    await state.clear()

@dp.callback_query(F.data == "send")
async def send(call: types.CallbackQuery):
    user_data = db.get_user_data(call.from_user.id)
    if user_data:
        try:
            await bot.send_message(
                admin_id,
                f"📨 <b>Новая заявка в Flared Team</b>\n\n"
                f"👤 <b>ID:</b> {call.from_user.id}\n"
                f"📛 <b>Username:</b> @{call.from_user.username}\n\n"
                f"📝 <b>{admin_question_1}:</b> {user_data[1]}\n\n"
                f"⏰ <b>{admin_question_2}:</b> {user_data[2]}\n\n"
                f"💼 <b>{admin_question_3}:</b> {user_data[3]}",
                parse_mode="HTML",
                reply_markup=get_application_admin_menu(call.from_user.id)
            )
            await call.message.edit_text("✅ Заявка отправлена на рассмотрение! Ожидайте решения администратора.")
        except Exception as e:
            await call.message.edit_text(f"Ошибка отправки заявки: {e}")
    else:
        await call.message.edit_text("Ошибка: данные не найдены")
    await call.answer()

if __name__ == "__main__":
    print("Бот запущен!")
    asyncio.run(dp.start_polling(bot))
