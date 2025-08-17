from aiogram.fsm.state import State, StatesGroup

class RegistrationStates(StatesGroup):
    waiting_for_full_name = State()
    waiting_for_address = State()
    waiting_for_consent = State()
    waiting_for_address_method = State()  # Выбор способа ввода адреса
    waiting_for_house_type = State()      # Выбор типа дома
    waiting_for_manual_address = State()  # Ввод адреса вручную
    waiting_for_entrance = State()        # Ввод подъезда (многоэтажка)
    waiting_for_floor = State()           # Ввод этажа (многоэтажка)
    waiting_for_apartment = State()       # Ввод квартиры (многоэтажка)