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

# Статические адреса векторов взгляда из таблицы Aloyark
CAM_X_ADDR = 0x1020970
CAM_Y_ADDR = 0x1020974
CAM_Z_ADDR = 0x1020978

# Горячие клавиши (NumLock = ВКЛ)
VK_RCONTROL = 0xA3  # Правый Ctrl -> Включить / Выключить фиксацию зума
VK_NUMPAD9 = 0x69  # Наезд линзы ВПЕРЕД (Зум вглубь экрана)
VK_NUMPAD3 = 0x63  # Отъезд линзы НАЗАД (Отдаление панорамы)
VK_NUMPAD5 = 0x65  # Сброс линзы в дефолтное состояние игры (1.0)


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


def run_vector_zoom():
    is_active = False
    toggle_cooldown = 0.0

    pid = get_pid_by_partial_name("nier")
    if not pid:
        print("❌ Процесс NieRAutomata.exe не найден. Сначала запустите игру!")
        return

    process_handle = kernel32.OpenProcess(PROCESS_ALL_ACCESS, False, pid)
    if not process_handle:
        print("❌ Не удалось открыть процесс.")
        return

    base_address = get_base_address(process_handle)
    print(f"✅ Успешное подключение! Base Address: {hex(base_address)}")
    print("\n🔮 РЕЖИМ ВЕКТОРНОГО МАСШТАБИРОВАНИЯ ЛИНЗЫ:")
    print("  [ПРАВЫЙ CTRL] -> Перехватить и зафиксировать управление векторами")
    print("  [Num 9]        -> Наезд картинки ВПЕРЕД (Вглубь триггеров)")
    print("  [Num 3]        -> Отъезд картинки НАЗАД (Расширение панорамы)")
    print("  [Num 5]        -> Сбросить линзу в норму (Коэффициент 1.0)")

    # Множитель длины вектора взгляда (1.0 - стандартная длина)
    zoom_multiplier = 1.0

    try:
        while True:
            current_time = time.time()

            # Считываем то, что игра считает сама в текущий кадр
            orig_x = read_float(process_handle, base_address + CAM_X_ADDR)
            orig_y = read_float(process_handle, base_address + CAM_Y_ADDR)
            orig_z = read_float(process_handle, base_address + CAM_Z_ADDR)

            # Переключение режима фиксации векторов
            if is_key_pressed(VK_RCONTROL) and (current_time - toggle_cooldown > 0.5):
                is_active = not is_active
                toggle_cooldown = current_time
                if is_active:
                    zoom_multiplier = 1.0
                    print("\n🟢 ВЕКТОРНЫЙ ПЕРЕХВАТ ВКЛЮЧЕН. Используйте Num9 / Num3 для зума!")
                else:
                    print("\n🔴 УПРАВЛЕНИЕ ВЕРНУЛОСЬ ДВИЖКУ ИГРЫ.")

            if is_active:
                # Изменение коэффициента масштабирования вектора при зажатии кнопок
                if is_key_pressed(VK_NUMPAD9):
                    zoom_multiplier += 0.01
                    if zoom_multiplier > 5.0: zoom_multiplier = 5.0  # Максимальный зум вперед
                    print(f"\r🔍 Коэффициент линзы: {zoom_multiplier:.2f}x (Наезд вперед)  ", end="")

                elif is_key_pressed(VK_NUMPAD3):
                    zoom_multiplier -= 0.01
                    if zoom_multiplier < 0.1: zoom_multiplier = 0.1  # Минимальный зум назад
                    print(f"\r🔍 Коэффициент линзы: {zoom_multiplier:.2f}x (Отъезд назад)  ", end="")

                elif is_key_pressed(VK_NUMPAD5):
                    zoom_multiplier = 1.0
                    print(f"\r🔄 Линза возвращена в норму (1.00x)  ", end="")

                # МАТЕМАТИЧЕСКИЙ ФОКУС: Модифицируем оригинальный взгляд игры на наш коэффициент
                mod_x = orig_x * zoom_multiplier
                mod_y = orig_y * zoom_multiplier
                mod_z = orig_z * zoom_multiplier

                # Силовым зажимом пишем измененный Forward-вектор в память кадра
                write_float(process_handle, base_address + CAM_X_ADDR, mod_x)
                write_float(process_handle, base_address + CAM_Y_ADDR, mod_y)
                write_float(process_handle, base_address + CAM_Z_ADDR, mod_z)

            time.sleep(0.002)  # Высокая частота опроса (500 Гц) для удержания кадра

    except KeyboardInterrupt:
        print("\n🛑 Скрипт остановлен.")
    finally:
        kernel32.CloseHandle(process_handle)


if __name__ == "__main__":
    run_vector_zoom()
