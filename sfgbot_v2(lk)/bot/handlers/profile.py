from dotenv import load_dotenv
import os
import aiohttp
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from bot.database.db import Database
from bot.states.registration import RegistrationStates
from bot.keyboards.inline import (
    get_profile_keyboard,
    get_main_menu_inline,
    get_address_input_method_keyboard,
    get_house_type_keyboard,
    get_back_to_previous_keyboard,
)

load_dotenv()
YANDEX_API_KEY = os.getenv("YANDEX_API_KEY")

router = Router()

@router.message(F.text == "Личный кабинет")
async def show_profile(message: Message):
    db = Database()
    user = db.get_user(message.from_user.id)

    if not user:
        await message.answer("Пожалуйста, зарегистрируйтесь с помощью команды /start.", reply_markup=get_main_menu_inline())
        return

    address_details = user['delivery_address'] or 'Не указан'
    if user['house_type'] == 'apartment' and user['entrance'] and user['floor'] and user['apartment']:
        address_details += f"\nПодъезд: {user['entrance']}, Этаж: {user['floor']}, Квартира: {user['apartment']}"
    elif user['house_type'] == 'private':
        address_details = user['delivery_address'] or 'Не указан'

    text = (
        f"Имя: {user['full_name']}\n"
        f"Телефон: {user['phone']}\n"
        f"Адрес доставки: {address_details}"
    )

    keyboard = get_profile_keyboard()
    keyboard.inline_keyboard.extend(get_main_menu_inline().inline_keyboard)

    await message.answer(text, reply_markup=keyboard)

@router.callback_query(F.data == "edit_address")
async def edit_address(callback: CallbackQuery, state: FSMContext):
    db = Database()
    user = db.get_user(callback.from_user.id)
    if not user:
        await callback.message.edit_text("Пожалуйста, зарегистрируйтесь с помощью команды /start.", reply_markup=get_main_menu_inline())
        await state.clear()
        await callback.answer()
        return

    await callback.message.edit_text(
        "Выберите способ ввода адреса:",
        reply_markup=get_address_input_method_keyboard()
    )
    await state.set_state(RegistrationStates.waiting_for_address_method)
    await callback.answer()

@router.callback_query(F.data == "address_map")
async def address_map(callback: CallbackQuery, state: FSMContext):
    if not YANDEX_API_KEY:
        print("Ошибка: YANDEX_API_KEY не указан в .env")
        await callback.message.edit_text(
            "Сервис геолокации недоступен. Обратитесь к администратору.",
            reply_markup=get_back_to_previous_keyboard("address_method")
        )
        await state.clear()
        await callback.answer()
        return

    await callback.message.edit_text(
        "Пожалуйста, отправьте геолокацию для указания нового адреса доставки.\n"
        "Нажмите на скрепку 📎 и выберите 'Геолокация'.",
        reply_markup=get_back_to_previous_keyboard("address_method")
    )
    await state.set_state(RegistrationStates.waiting_for_address)
    await callback.answer()

@router.callback_query(F.data == "address_manual")
async def address_manual(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Выберите тип дома:",
        reply_markup=get_house_type_keyboard()
    )
    await state.set_state(RegistrationStates.waiting_for_house_type)
    await callback.answer()

@router.callback_query(RegistrationStates.waiting_for_house_type, F.data == "house_apartment")
async def house_apartment(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    address_source = data.get("address_source")
    if address_source == "map":
        await callback.message.edit_text(
            "Введите номер подъезда:",
            reply_markup=get_back_to_previous_keyboard("house_type")
        )
        await state.set_state(RegistrationStates.waiting_for_entrance)
        await state.update_data(house_type="apartment")
    else:
        await callback.message.edit_text(
            "Введите адрес (улица, дом):",
            reply_markup=get_back_to_previous_keyboard("house_type")
        )
        await state.set_state(RegistrationStates.waiting_for_manual_address)
        await state.update_data(house_type="apartment")
    await callback.answer()

@router.callback_query(RegistrationStates.waiting_for_house_type, F.data == "house_private")
async def house_private(callback: CallbackQuery, state: FSMContext):
    db = Database()
    user = db.get_user(callback.from_user.id)
    if not user:
        await callback.message.edit_text(
            "Пожалуйста, зарегистрируйтесь с помощью команды /start.",
            reply_markup=get_main_menu_inline()
        )
        await state.clear()
        await callback.answer()
        return

    data = await state.get_data()
    address_source = data.get("address_source")
    if address_source == "map":
        address = data.get("delivery_address")
        try:
            db.update_user(
                callback.from_user.id,
                {
                    "delivery_address": address,
                    "house_type": "private",
                    "entrance": None,
                    "floor": None,
                    "apartment": None
                }
            )
            await callback.message.edit_text(f"Адрес доставки обновлён: {address}")
            # Проверяем пользователя ещё раз перед вызовом show_profile
            user = db.get_user(callback.from_user.id)
            if user:
                address_details = user['delivery_address'] or 'Не указан'
                text = (
                    f"Имя: {user['full_name']}\n"
                    f"Телефон: {user['phone']}\n"
                    f"Адрес доставки: {address_details}"
                )
                keyboard = get_profile_keyboard()
                keyboard.inline_keyboard.extend(get_main_menu_inline().inline_keyboard)
                await callback.message.answer(text, reply_markup=keyboard)
            else:
                await callback.message.answer(
                    "Пожалуйста, зарегистрируйтесь с помощью команды /start.",
                    reply_markup=get_main_menu_inline()
                )
            await state.clear()
        except Exception as e:
            print(f"Ошибка при обновлении адреса: {e}")
            await callback.message.edit_text(
                "Произошла ошибка при сохранении адреса. Попробуйте снова.",
                reply_markup=get_main_menu_inline()
            )
            await state.clear()
    else:
        await callback.message.edit_text(
            "Введите адрес (улица, дом):",
            reply_markup=get_back_to_previous_keyboard("house_type")
        )
        await state.set_state(RegistrationStates.waiting_for_manual_address)
        await state.update_data(house_type="private")
    await callback.answer()

@router.callback_query(F.data.startswith("back_to_"))
async def back_to_previous(callback: CallbackQuery, state: FSMContext):
    previous_step = callback.data.split("back_to_")[1]
    db = Database()
    user = db.get_user(callback.from_user.id)

    if not user:
        await callback.message.edit_text("Пожалуйста, зарегистрируйтесь с помощью команды /start.", reply_markup=get_main_menu_inline())
        await state.clear()
        await callback.answer()
        return

    if previous_step == "profile":
        await show_profile(callback.message)
        await state.clear()
    elif previous_step == "address_method":
        await callback.message.edit_text(
            "Выберите способ ввода адреса:",
            reply_markup=get_address_input_method_keyboard()
        )
        await state.set_state(RegistrationStates.waiting_for_address_method)
    elif previous_step == "house_type":
        await callback.message.edit_text(
            "Выберите тип дома:",
            reply_markup=get_house_type_keyboard()
        )
        await state.set_state(RegistrationStates.waiting_for_house_type)
    elif previous_step == "manual_address":
        await callback.message.edit_text(
            "Выберите тип дома:",
            reply_markup=get_house_type_keyboard()
        )
        await state.set_state(RegistrationStates.waiting_for_house_type)
    elif previous_step == "entrance":
        await callback.message.edit_text(
            "Введите адрес (улица, дом):" if (await state.get_data()).get("address_source") != "map" else
            "Выберите тип дома:",
            reply_markup=get_back_to_previous_keyboard("house_type")
        )
        await state.set_state(
            RegistrationStates.waiting_for_manual_address
            if (await state.get_data()).get("address_source") != "map"
            else RegistrationStates.waiting_for_house_type
        )
    elif previous_step == "floor":
        await callback.message.edit_text(
            "Введите номер подъезда:",
            reply_markup=get_back_to_previous_keyboard("manual_address" if (await state.get_data()).get("address_source") != "map" else "house_type")
        )
        await state.set_state(RegistrationStates.waiting_for_entrance)
    elif previous_step == "apartment":
        await callback.message.edit_text(
            "Введите этаж:",
            reply_markup=get_back_to_previous_keyboard("entrance")
        )
        await state.set_state(RegistrationStates.waiting_for_floor)

    await callback.answer()

@router.message(RegistrationStates.waiting_for_address, F.location)
async def process_address(message: Message, state: FSMContext):
    db = Database()
    user = db.get_user(message.from_user.id)
    if not user:
        await message.answer("Пожалуйста, зарегистрируйтесь с помощью команды /start.", reply_markup=get_main_menu_inline())
        await state.clear()
        return

    if not YANDEX_API_KEY:
        print("Ошибка: YANDEX_API_KEY не указан в .env")
        await message.answer(
            "Сервис геолокации недоступен. Обратитесь к администратору.",
            reply_markup=get_back_to_previous_keyboard("address_method")
        )
        await state.clear()
        return

    location = message.location
    lat = location.latitude
    lon = location.longitude

    async with aiohttp.ClientSession() as session:
        url = f"https://geocode-maps.yandex.ru/1.x/?apikey={YANDEX_API_KEY}&format=json&geocode={lon},{lat}"
        try:
            async with session.get(url, timeout=5) as response:
                if response.status != 200:
                    print(f"Ошибка Yandex API: статус {response.status}")
                    await message.answer("Ошибка при получении адреса. Попробуйте снова.", reply_markup=get_back_to_previous_keyboard("address_method"))
                    return
                result = await response.json()
                try:
                    address = result['response']['GeoObjectCollection']['featureMember'][0]['GeoObject']['metaDataProperty']['GeocoderMetaData']['text']
                except (KeyError, IndexError):
                    print(f"Ошибка парсинга ответа Yandex API: {result}")
                    await message.answer("Не удалось определить адрес. Попробуйте другую точку.", reply_markup=get_back_to_previous_keyboard("address_method"))
                    return
        except aiohttp.ClientError as e:
            print(f"Ошибка подключения к Yandex API: {e}")
            await message.answer("Ошибка соединения с сервисом геолокации. Попробуйте позже.", reply_markup=get_back_to_previous_keyboard("address_method"))
            return

    await state.update_data(delivery_address=address)
    await message.answer(
        "Выберите тип дома:",
        reply_markup=get_house_type_keyboard()
    )
    await state.set_state(RegistrationStates.waiting_for_house_type)
    await state.update_data(address_source="map")

@router.message(RegistrationStates.waiting_for_manual_address)
async def process_manual_address(message: Message, state: FSMContext):
    db = Database()
    user = db.get_user(message.from_user.id)
    if not user:
        await message.answer("Пожалуйста, зарегистрируйтесь с помощью команды /start.", reply_markup=get_main_menu_inline())
        await state.clear()
        return

    data = await state.get_data()
    house_type = data.get("house_type")
    address = message.text.strip()

    if not address:
        await message.answer(
            "Адрес не может быть пустым. Пожалуйста, введите адрес (улица, дом):",
            reply_markup=get_back_to_previous_keyboard("house_type")
        )
        return

    await state.update_data(delivery_address=address)

    if house_type == "apartment":
        await message.answer(
            "Введите номер подъезда:",
            reply_markup=get_back_to_previous_keyboard("manual_address")
        )
        await state.set_state(RegistrationStates.waiting_for_entrance)
    else:  # house_type == "private"
        db.update_user(
            message.from_user.id,
            {
                "delivery_address": address,
                "house_type": "private",
                "entrance": None,
                "floor": None,
                "apartment": None
            }
        )
        await message.answer(f"Адрес доставки обновлён: {address}")
        await show_profile(message)
        await state.clear()

@router.message(RegistrationStates.waiting_for_entrance)
async def process_entrance(message: Message, state: FSMContext):
    db = Database()
    user = db.get_user(message.from_user.id)
    if not user:
        await message.answer("Пожалуйста, зарегистрируйтесь с помощью команды /start.", reply_markup=get_main_menu_inline())
        await state.clear()
        return

    entrance = message.text.strip()
    if not entrance:
        await message.answer(
            "Номер подъезда не может быть пустым. Пожалуйста, введите номер подъезда:",
            reply_markup=get_back_to_previous_keyboard("manual_address" if (await state.get_data()).get("address_source") != "map" else "house_type")
        )
        return

    await state.update_data(entrance=entrance)
    await message.answer(
        "Введите этаж:",
        reply_markup=get_back_to_previous_keyboard("entrance")
    )
    await state.set_state(RegistrationStates.waiting_for_floor)

@router.message(RegistrationStates.waiting_for_floor)
async def process_floor(message: Message, state: FSMContext):
    db = Database()
    user = db.get_user(message.from_user.id)
    if not user:
        await message.answer("Пожалуйста, зарегистрируйтесь с помощью команды /start.", reply_markup=get_main_menu_inline())
        await state.clear()
        return

    floor = message.text.strip()
    if not floor:
        await message.answer(
            "Этаж не может быть пустым. Пожалуйста, введите этаж:",
            reply_markup=get_back_to_previous_keyboard("entrance")
        )
        return

    await state.update_data(floor=floor)
    await message.answer(
        "Введите номер квартиры:",
        reply_markup=get_back_to_previous_keyboard("floor")
    )
    await state.set_state(RegistrationStates.waiting_for_apartment)

@router.message(RegistrationStates.waiting_for_apartment)
async def process_apartment(message: Message, state: FSMContext):
    db = Database()
    user = db.get_user(message.from_user.id)
    if not user:
        await message.answer("Пожалуйста, зарегистрируйтесь с помощью команды /start.", reply_markup=get_main_menu_inline())
        await state.clear()
        return

    apartment = message.text.strip()
    if not apartment:
        await message.answer(
            "Номер квартиры не может быть пустым. Пожалуйста, введите номер квартиры:",
            reply_markup=get_back_to_previous_keyboard("floor")
        )
        return

    data = await state.get_data()
    db.update_user(
        message.from_user.id,
        {
            "delivery_address": data["delivery_address"],
            "house_type": "apartment",
            "entrance": data["entrance"],
            "floor": data["floor"],
            "apartment": apartment
        }
    )

    address_details = f"{data['delivery_address']}, подъезд {data['entrance']}, этаж {data['floor']}, квартира {apartment}"
    await message.answer(f"Адрес доставки обновлён: {address_details}")
    await show_profile(message)
    await state.clear()

@router.message(RegistrationStates.waiting_for_address)
async def process_invalid_address(message: Message):
    await message.answer(
        "Пожалуйста, отправьте геолокацию через кнопку со скрепкой 📎, выбрав 'Геолокация'.",
        reply_markup=get_back_to_previous_keyboard("address_method")
    )

@router.message(RegistrationStates.waiting_for_house_type)
async def process_invalid_house_type(message: Message):
    await message.answer(
        "Пожалуйста, выберите тип дома с помощью кнопок.",
        reply_markup=get_house_type_keyboard()
    )

@router.message(RegistrationStates.waiting_for_address_method)
async def process_invalid_address_method(message: Message):
    await message.answer(
        "Пожалуйста, выберите способ ввода адреса с помощью кнопок.",
        reply_markup=get_address_input_method_keyboard()
    )