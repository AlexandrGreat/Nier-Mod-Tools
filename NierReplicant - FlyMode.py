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

PROCESS_NAME = "NieR Replicant ver.1.22474487139.exe"
ACTOR_PLAYABLE_OFFSET = 0x26F9560
OFFSET_X = 0x9C
OFFSET_Y = 0xAC
OFFSET_Z = 0xBC
OFFSET_HEALTH = 0x4C
OFFSET_ZONE = 0x4

STEP = 1.0

VK_RCONTROL = 0xA3
VK_NUMPAD4 = 0x64  # X-
VK_NUMPAD6 = 0x66  # X+
VK_NUMPAD8 = 0x69  # Y+ (Высота вверх)
VK_NUMPAD2 = 0x63  # Y- (Высота вниз)
VK_NUMPAD9 = 0x62  # Z+
VK_NUMPAD3 = 0x68  # Z-
VK_ADD = 0x6B       # Numpad +
VK_SUBTRACT = 0x6D  # Numpad -

def get_base_address(process_handle):
    hMods = (wintypes.HMODULE * 1024)()
    cbNeeded = wintypes.DWORD()
    success = psapi.EnumProcessModules(process_handle, hMods, ctypes.sizeof(hMods), ctypes.byref(cbNeeded))
    if success:
        return hMods[0]
    return None

def get_pid_by_partial_name(partial_name):
    try:
        output = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH']).decode('cp866', errors='ignore')
        partial_name_lower = partial_name.lower()
        for line in output.splitlines():
            if not line.strip():
                continue
            parts = line.split('","')
            if len(parts) >= 2:
                process_name = parts[0].strip('"').lower()
                if partial_name_lower in process_name:
                    pid = int(parts[1].strip('"'))
                    return pid
    except Exception as e:
        print(f"❌ Ошибка при поиске процесса: {e}")
    return None

def read_longlong(process_handle, address):
    buffer = ctypes.c_uint64()
    bytes_read = ctypes.c_size_t()
    kernel32.ReadProcessMemory(process_handle, ctypes.c_void_p(address), ctypes.byref(buffer), ctypes.sizeof(buffer),
                               ctypes.byref(bytes_read))
    return buffer.value

def read_float(process_handle, address):
    buffer = ctypes.c_float()
    bytes_read = ctypes.c_size_t()
    kernel32.ReadProcessMemory(process_handle, ctypes.c_void_p(address), ctypes.byref(buffer), ctypes.sizeof(buffer),
                               ctypes.byref(bytes_read))
    return buffer.value

def write_float(process_handle, address, value):
    c_float_value = ctypes.c_float(value)
    bytes_written = ctypes.c_size_t()
    kernel32.WriteProcessMemory(process_handle, ctypes.c_void_p(address), ctypes.byref(c_float_value),
                                ctypes.sizeof(c_float_value), ctypes.byref(bytes_written))

def write_int(process_handle, address, value):
    buffer = ctypes.c_int(value)
    kernel32.WriteProcessMemory(process_handle, ctypes.c_void_p(address), ctypes.byref(buffer), ctypes.sizeof(buffer), None)

def read_string(process_handle, address, max_len=64):
    buffer = ctypes.create_string_buffer(max_len)
    bytes_read = ctypes.c_size_t()
    kernel32.ReadProcessMemory(process_handle, ctypes.c_void_p(address), buffer, max_len, ctypes.byref(bytes_read))
    return buffer.value.decode('utf-8', errors='ignore')

def is_key_pressed(vk_code):
    return user32.GetAsyncKeyState(vk_code) & 0x8000 != 0

def run_nudge_mode():
    is_flying = False
    toggle_cooldown = 0.0
    step_values = [0.001, 0.005, 0.01, 0.05, 0.1, 0.25, 0.5, 1.0]
    current_step_index = len(step_values) - 1
    STEP = step_values[current_step_index]
    step_cooldown = 0.0

    pid = get_pid_by_partial_name("nier")
    if not pid:
        print(f"❌ Процесс игры не найден.")
        return

    process_handle = kernel32.OpenProcess(PROCESS_ALL_ACCESS, False, pid)
    if not process_handle:
        print("❌ Не удалось открыть процесс. Запусти скрипт от имени Администратора!")
        return

    base_address = get_base_address(process_handle)
    print(f"✅ Подключено к игре (PID: {pid}). Base Address: {hex(base_address)}")

    print("\n🕹 Nudge-мод активирован! Возвращайся в игру.")
    print("Удерживай клавиши Numpad для плавного перемещения (NumLock = ВКЛ):")
    print("  [Num 6] / [Num 4] -> Движение по X")
    print("  [Num 8] / [Num 2] -> Движение по Z")
    print("  [Num 3] / [Num 9] -> Движение по Y (height)")
    print("Нажми Ctrl+C в консоли для остановки скрипта.\n")

    last_actor_ptr = 0

    try:
        print("Скрипт запущен! Нажми ПРАВЫЙ CTRL для ручного управления.")
        print("Используй Numpad + и Numpad - для изменения скорости полета.")

        while True:
            actor_ptr = read_longlong(process_handle, base_address + ACTOR_PLAYABLE_OFFSET)
            current_time = time.time()

            if actor_ptr != 0:

                if last_actor_ptr == 0:
                    last_actor_ptr = actor_ptr
                elif actor_ptr != last_actor_ptr:
                    if is_flying:
                        is_flying = False
                        print("⚠️ Указатель Нира изменился! Смена зоны. Полет ОТКЛЮЧЕН.")
                    last_actor_ptr = actor_ptr

                if is_flying:
                    actual_x = read_float(process_handle, actor_ptr + OFFSET_X)
                    actual_y = read_float(process_handle, actor_ptr + OFFSET_Y)
                    actual_z = read_float(process_handle, actor_ptr + OFFSET_Z)

                    dist_sq = (actual_x - target_x) ** 2 + (actual_y - target_y) ** 2 + (actual_z - target_z) ** 2

                    if dist_sq > 2500.0:
                        is_flying = False
                        print("⚠️ Движок переместил персонажа (Катсцена/Загрузка). Полет ОТКЛЮЧЕН.")
                        continue

                if current_time - step_cooldown > 0.2:
                    if is_key_pressed(VK_ADD) and current_step_index < len(step_values) - 1:
                        current_step_index += 1
                        STEP = step_values[current_step_index]
                        step_cooldown = current_time
                        print(f"⏩ Скорость: {STEP}")

                    elif is_key_pressed(VK_SUBTRACT) and current_step_index > 0:
                        current_step_index -= 1
                        STEP = step_values[current_step_index]
                        step_cooldown = current_time
                        print(f"🐌 Скорость: {STEP}")

                if is_key_pressed(VK_RCONTROL) and (current_time - toggle_cooldown > 0.5):
                    is_flying = not is_flying
                    toggle_cooldown = current_time

                    if is_flying:
                        start_x = read_float(process_handle, actor_ptr + OFFSET_X)
                        start_y = read_float(process_handle, actor_ptr + OFFSET_Y)
                        start_z = read_float(process_handle, actor_ptr + OFFSET_Z)
                        target_x, target_y, target_z = start_x, start_y, start_z
                        last_reset_time = current_time
                        print("🟢 ПОЛЕТ ВКЛЮЧЕН.")
                    else:
                        print("🔴 ПОЛЕТ ВЫКЛЮЧЕН.")

                if is_flying:
                    if is_key_pressed(VK_NUMPAD6):
                        target_x += STEP
                    elif is_key_pressed(VK_NUMPAD4):
                        target_x -= STEP

                    if is_key_pressed(VK_NUMPAD8):
                        target_y += STEP
                    elif is_key_pressed(VK_NUMPAD2):
                        target_y -= STEP

                    if is_key_pressed(VK_NUMPAD9):
                        target_z += STEP
                    elif is_key_pressed(VK_NUMPAD3):
                        target_z -= STEP

                    if current_time - last_reset_time >= 2.0:
                        write_float(process_handle, actor_ptr + OFFSET_X, start_x)
                        write_float(process_handle, actor_ptr + OFFSET_Y, start_y)
                        write_float(process_handle, actor_ptr + OFFSET_Z, start_z)

                        time.sleep(0.05)

                        write_float(process_handle, actor_ptr + OFFSET_X, target_x)
                        write_float(process_handle, actor_ptr + OFFSET_Y, target_y)
                        write_float(process_handle, actor_ptr + OFFSET_Z, target_z)

                        last_reset_time = time.time()
                    else:
                        write_float(process_handle, actor_ptr + OFFSET_X, target_x)
                        write_float(process_handle, actor_ptr + OFFSET_Y, target_y)
                        write_float(process_handle, actor_ptr + OFFSET_Z, target_z)

            time.sleep(0.01)

    except KeyboardInterrupt:
        print("\n🛑 Скрипт остановлен пользователем.")
    finally:
        kernel32.CloseHandle(process_handle)

if __name__ == "__main__":
    run_nudge_mode()
