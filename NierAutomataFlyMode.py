import ctypes
from ctypes import wintypes
import subprocess
import time

PROCESS_ALL_ACCESS = 0x1F0FFF

kernel32 = ctypes.windll.kernel32
user32 = ctypes.windll.user32
psapi = ctypes.windll.psapi

kernel32.ReadProcessMemory.argtypes = [wintypes.HANDLE, wintypes.LPCVOID, wintypes.LPVOID, ctypes.c_size_t,
                                       ctypes.POINTER(ctypes.c_size_t)]
kernel32.WriteProcessMemory.argtypes = [wintypes.HANDLE, wintypes.LPVOID, wintypes.LPCVOID, ctypes.c_size_t,
                                        ctypes.POINTER(ctypes.c_size_t)]
psapi.EnumProcessModules.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.HMODULE), wintypes.DWORD,
                                     ctypes.POINTER(wintypes.DWORD)]

PROCESS_NAME = "NieRAutomata.exe"

# Стабильный рабочий указатель на игрока из таблицы Aloyark
ACTOR_PLAYABLE_OFFSET = 0x1020948

# Оси координат персонажа
OFFSET_X = 0x50
OFFSET_Y = 0x54  # Высота
OFFSET_Z = 0x58

# Оси физической скорости (Зануление убирает гравитацию)
OFFSET_VEL_X = 0x90
OFFSET_VEL_Y = 0x94
OFFSET_VEL_Z = 0x98

# Горячие клавиши полета (NumLock = ВКЛ)
VK_RCONTROL = 0xA3  # Правый Ctrl -> Вкл/Выкл Полет
VK_ADD = 0x6B  # Numpad + -> Быстрее
VK_SUBTRACT = 0x6D  # Numpad - -> Медленнее

VK_NUMPAD6 = 0x66  # Лететь Вправо
VK_NUMPAD4 = 0x64  # Лететь Влево

# ИСПРАВЛЕНО ПО ЗАПРОСУ: Оси переставлены местами!
VK_NUMPAD8 = 0x68  # Лететь ВПЕРЕД (Ось Z)
VK_NUMPAD2 = 0x62  # Лететь НАЗАД  (Ось Z)
VK_NUMPAD9 = 0x69  # Лететь ВВЕРХ  (Высота / Ось Y)
VK_NUMPAD3 = 0x63  # Лететь ВНИЗ  (Высота / Ось Y)

# ДОБАВЛЕНО ПО ЗАПРОСУ: Раскладка IJKL для свободного вращения камерой
VK_I = 0x49  # Камера ВВЕРХ
VK_K = 0x4B  # Камера ВНИЗ
VK_J = 0x4A  # Камера ВЛЕВО
VK_L = 0x4C  # Камера ВПРАВО

# Константа Windows для симуляции мыши
MOUSEEVENTF_MOVE = 0x0001


def get_base_address(process_handle):
    hMods = (wintypes.HMODULE * 1024)()
    cbNeeded = wintypes.DWORD()
    success = psapi.EnumProcessModules(process_handle, hMods, ctypes.sizeof(hMods), ctypes.byref(cbNeeded))
    if success:
        return hMods[0]  # <--- ИСПРАВЛЕНО: берем [0] элемент массива (чистый адрес .exe)
    return None

def get_pid_by_partial_name(partial_name):
    try:
        output = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH']).decode('cp866', errors='ignore')
        partial_name_lower = partial_name.lower()
        for line in output.splitlines():
            if not line.strip():
                continue
            parts = [p.strip('"') for p in line.split('","')]
            if len(parts) >= 2:
                process_name = parts[0].lower()
                if partial_name_lower in process_name:
                    return int(parts[1])
    except Exception as e:
        print(f"❌ Ошибка поиска PID: {e}")
    return None


def read_longlong(process_handle, address):
    buffer = ctypes.c_uint64()
    kernel32.ReadProcessMemory(process_handle, ctypes.c_void_p(address), ctypes.byref(buffer), ctypes.sizeof(buffer),
                               None)
    return buffer.value


def read_float(process_handle, address):
    buffer = ctypes.c_float()
    kernel32.ReadProcessMemory(process_handle, ctypes.c_void_p(address), ctypes.byref(buffer), ctypes.sizeof(buffer),
                               None)
    return buffer.value


def write_float(process_handle, address, value):
    c_float_value = ctypes.c_float(value)
    kernel32.WriteProcessMemory(process_handle, ctypes.c_void_p(address), ctypes.byref(c_float_value),
                                ctypes.sizeof(c_float_value), None)


def is_key_pressed(vk_code):
    return user32.GetAsyncKeyState(vk_code) & 0x8000 != 0


def move_mouse(dx, dy):
    user32.mouse_event(MOUSEEVENTF_MOVE, int(dx), int(dy), 0, 0)


def run_ghost_trainer():
    is_flying = False
    toggle_cooldown = 0.0
    step_cooldown = 0.0

    step_values = [0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
    current_step_index = 3  # Начальная скорость 1.0
    STEP = step_values[current_step_index]

    # Чувствительность вращения камеры кнопками IJKL
    CAM_SPEED = 10

    pid = get_pid_by_partial_name("nier")
    if not pid:
        print("❌ Процесс NieRAutomata.exe не найден. Запустите игру!")
        return

    process_handle = kernel32.OpenProcess(PROCESS_ALL_ACCESS, False, pid)
    if not process_handle:
        print("❌ Не удалось открыть процесс.")
        return

    base_address = get_base_address(process_handle)
    print(f"✅ Подключено! Base Address: {hex(base_address)}")
    print("\n🛸 ПРИЗРАЧНЫЙ ПОЛЕТ & СВОБОДНЫЙ ОБЗОР IJKL:")
    print("  [ПРАВЫЙ CTRL]      -> Включить / Выключить режим полета")
    print("  [Num +] / [Num -] -> Скорость изменения осей")
    print("\n🕹 Управление полетом персонажа (Новая раскладка):")
    print("  [Num 8] / [Num 2] -> Полет ВПЕРЕД / НАЗАД")
    print("  [Num 6] / [Num 4] -> Полет ВПРАВО / ВЛЕВО")
    print("  [Num 9] / [Num 3] -> Полет строго ВВЕРХ / ВНИЗ (Высота)")
    print("\n📸 Управление свободной камерой в полете:")
    print("  [I] / [K] -> Наклон камеры ВВЕРХ / ВНИЗ")
    print("  [J] / [L] -> Вращение камеры ВЛЕВО / ВПРАВО")

    target_x, target_y, target_z = None, None, None

    try:
        while True:
            current_time = time.time()
            actor_ptr = read_longlong(process_handle, base_address + ACTOR_PLAYABLE_OFFSET)

            if actor_ptr == 0:
                time.sleep(0.05)
                continue

            actual_x = read_float(process_handle, actor_ptr + OFFSET_X)
            actual_y = read_float(process_handle, actor_ptr + OFFSET_Y)
            actual_z = read_float(process_handle, actor_ptr + OFFSET_Z)

            # Скорость полета
            if current_time - step_cooldown > 0.2:
                if is_key_pressed(VK_ADD) and current_step_index < len(step_values) - 1:
                    current_step_index += 1
                    STEP = step_values[current_step_index]
                    step_cooldown = current_time
                    print(f"⏩ Скорость полета: {STEP}")
                elif is_key_pressed(VK_SUBTRACT) and current_step_index > 0:
                    current_step_index -= 1
                    STEP = step_values[current_step_index]
                    step_cooldown = current_time
                    print(f"🐌 Скорость полета: {STEP}")

            # Включение / Выключение полета
            if is_key_pressed(VK_RCONTROL) and (current_time - toggle_cooldown > 0.5):
                is_flying = not is_flying
                toggle_cooldown = current_time
                if is_flying:
                    target_x, target_y, target_z = actual_x, actual_y, actual_z
                    print("🟢 РЕЖИМ ПРИЗРАКА АКТИВИРОВАН.")
                else:
                    target_x, target_y, target_z = None, None, None
                    print("🔴 ПОЛЕТ ОТКЛЮЧЕН.")

            # Драйверная симуляция свободной камеры на IJKL (работает всегда!)
            mx, my = 0, 0
            if is_key_pressed(VK_L):
                mx += CAM_SPEED
            elif is_key_pressed(VK_J):
                mx -= CAM_SPEED
            if is_key_pressed(VK_I): my -= CAM_SPEED
            if is_key_pressed(VK_K): my += CAM_SPEED

            if mx != 0 or my != 0:
                move_mouse(mx, my)

            # Логика перемещения осей полета
            if is_flying:
                if target_x is None or target_y is None or target_z is None:
                    target_x, target_y, target_z = actual_x, actual_y, actual_z

                moved = False
                dx, dy, dz = 0.0, 0.0, 0.0

                if is_key_pressed(VK_NUMPAD6):
                    dx += STEP; moved = True
                elif is_key_pressed(VK_NUMPAD4):
                    dx -= STEP; moved = True

                # МЕНЯЕМ МЕСТАМИ: NUM9/3 теперь отвечают за чистую высоту (Ось Y)
                if is_key_pressed(VK_NUMPAD9):
                    dy += STEP; moved = True
                elif is_key_pressed(VK_NUMPAD3):
                    dy -= STEP; moved = True

                # МЕНЯЕМ МЕСТАМИ: NUM8/2 теперь отвечают за движение Вперед/Назад (Ось Z)
                if is_key_pressed(VK_NUMPAD8):
                    dz += STEP; moved = True
                elif is_key_pressed(VK_NUMPAD2):
                    dz -= STEP; moved = True

                if moved:
                    target_x += dx
                    target_y += dy
                    target_z += dz

                # Зануляем физическую скорость кадра, обходя гравитацию
                write_float(process_handle, actor_ptr + OFFSET_VEL_X, 0.0)
                write_float(process_handle, actor_ptr + OFFSET_VEL_Y, 0.0)
                write_float(process_handle, actor_ptr + OFFSET_VEL_Z, 0.0)

                # Удерживаем координаты в 3D-пространстве
                write_float(process_handle, actor_ptr + OFFSET_X, target_x)
                write_float(process_handle, actor_ptr + OFFSET_Y, target_y)
                write_float(process_handle, actor_ptr + OFFSET_Z, target_z)

            time.sleep(0.002)  # Частота 500 Гц для идеальной плавности удержания

    except KeyboardInterrupt:
        print("\n🛑 Скрипт остановлен.")
    finally:
        kernel32.CloseHandle(process_handle)


if __name__ == "__main__":
    run_ghost_trainer()
