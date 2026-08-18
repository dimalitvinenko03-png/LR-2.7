"""
Файл: main.py
Головна точка входу системи запису на прийом до приватної клініки.

Реалізує:
    - нескінченний цикл while True (життєвий цикл консольного інтерфейсу);
    - диспетчеризацію команд користувача через match/case;
    - стійкість до відмов (Fault Tolerance) за допомогою try...except
      усередині головного циклу;
    - безпечний вихід із програми з попереднім автозбереженням стану.
"""

import os
import sys
from datetime import datetime

from clinic_system import (
    ClinicRegistry,
    PatientRecord,
    DoctorSpecialty,
    Consultation,
    Procedure,
)


# Прив'язуємо шляхи до файлів до розташування самого main.py, а не до
# поточної робочої директорії, з якої запущено інтерпретатор Python.
# Це усуває помилку "config.json не знайдено", коли скрипт запускають
# не з тієї папки (наприклад, подвійним кліком або з іншої консолі).
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
BACKUP_FILE = os.path.join(BASE_DIR, "clinic_backup.pkl")
REPORT_FILE = os.path.join(BASE_DIR, "schedule_report.csv")


# ---------------------------------------------------------------------------
# Допоміжні функції для інтерактивного вводу з консолі
# ---------------------------------------------------------------------------
def prompt_int(message):
    raw = input(message).strip()
    return int(raw)


def prompt_float(message):
    raw = input(message).strip()
    return float(raw.replace(",", "."))


def prompt_datetime(message):
    raw = input(message).strip()
    return datetime.strptime(raw, "%d.%m.%Y %H:%M")


def prompt_specialty():
    options = list(DoctorSpecialty)
    print("  Оберіть спеціальність лікаря:")
    for i, s in enumerate(options, start=1):
        print(f"    {i}. {s.value}")
    raw = input("  Номер спеціальності: ").strip()
    index = int(raw)
    if not (1 <= index <= len(options)):
        raise ValueError(f"Номер спеціальності має бути від 1 до {len(options)}!")
    return options[index - 1]


def prompt_patient():
    full_name = input("  ПІБ пацієнта: ").strip()
    if not full_name:
        raise ValueError("ПІБ пацієнта не може бути порожнім!")
    age = prompt_int("  Вік пацієнта: ")
    if age <= 0 or age > 130:
        raise ValueError("Вік пацієнта має бути коректним додатним числом!")
    blood_type = input("  Група крові (наприклад II(A) Rh+): ").strip()
    return PatientRecord(full_name=full_name, age=age, blood_type=blood_type)


def prompt_new_appointment(next_id):
    print("\nТип запису:")
    print("  1. Консультація")
    print("  2. Процедура")
    kind = input("Оберіть тип (1/2): ").strip()

    patient = prompt_patient()
    doctor_name = input("  ПІБ лікаря: ").strip()
    if not doctor_name:
        raise ValueError("ПІБ лікаря не може бути порожнім!")
    specialty = prompt_specialty()
    appointment_time = prompt_datetime("  Дата та час прийому (дд.мм.рррр гг:хх): ")
    base_price = prompt_float("  Базова ціна прийому (грн): ")
    if base_price <= 0:
        raise ValueError("Базова ціна має бути додатним числом!")

    appointment_id = f"A-{next_id:03d}"

    if kind == "2":
        procedure_name = input("  Назва процедури: ").strip()
        if not procedure_name:
            raise ValueError("Назва процедури не може бути порожньою!")
        duration_minutes = prompt_int("  Тривалість процедури (хв): ")
        if duration_minutes <= 0:
            raise ValueError("Тривалість процедури має бути додатним числом!")
        return Procedure(appointment_id, patient, doctor_name, specialty,
                          appointment_time, base_price, procedure_name, duration_minutes)
    else:
        repeat_raw = input("  Це повторний візит? (т/н): ").strip().lower()
        is_repeat_visit = repeat_raw in ("т", "так", "y", "yes")
        return Consultation(appointment_id, patient, doctor_name, specialty,
                             appointment_time, base_price, is_repeat_visit)


def show_menu(registry: ClinicRegistry):
    clinic_name = registry.config.get("clinic_name", "(налаштування не завантажено)")
    print("\n" + "=" * 60)
    print(f"  {clinic_name}")
    print("  Система запису на прийом до приватної клініки")
    print("=" * 60)
    print("1. Показати всі записи (відсортовані за часом)")
    print("2. Додати новий запис на прийом")
    print("3. Зберегти стан системи (backup, pickle)")
    print("4. Завантажити стан системи (restore, pickle)")
    print("5. Експортувати звіт у CSV")
    print("0. Вихід із програми")
    print("=" * 60)


def display_all(registry: ClinicRegistry):
    appointments = registry.get_sorted_appointments()
    if not appointments:
        print("[Info] Записів поки немає.")
        return
    print("\n--- Розклад (відсортований за часом прийому) ---")
    for a in appointments:
        print(a)


# ---------------------------------------------------------------------------
# Точка входу: інтерактивне консольне меню
# ---------------------------------------------------------------------------
def run_menu():
    registry = ClinicRegistry()

    # Автозавантаження налаштувань (якщо файлу немає - працюємо зі стандартними)
    try:
        registry.load_config(CONFIG_FILE)
    except FileNotFoundError:
        print("[Warning] config.json не знайдено поруч зі скриптом. "
              "Використовуються значення за замовчуванням.")

    # Автовідновлення попереднього стану, якщо є резервна копія
    registry.load_system_state(BACKUP_FILE)

    next_id = registry.count() + 1

    print("Ласкаво просимо до Clinic Appointment System v1.0")

    # Головний життєвий цикл консольного інтерфейсу
    while True:
        show_menu(registry)
        choice = input("Ваш вибір: ").strip()

        try:
            match choice:
                case "1":
                    display_all(registry)

                case "2":
                    appointment = prompt_new_appointment(next_id)
                    registry.add_appointment(appointment)
                    next_id += 1
                    print(f"[OK] Запис додано: {appointment}")

                case "3":
                    registry.save_system_state(BACKUP_FILE)

                case "4":
                    registry.load_system_state(BACKUP_FILE)
                    next_id = registry.count() + 1

                case "5":
                    registry.export_schedule_report(REPORT_FILE)

                case "0":
                    print("\nЗавершення роботи. Дякуємо, що користувалися нашою системою!")
                    # Гарантоване збереження перед виходом
                    registry.save_system_state(BACKUP_FILE)
                    sys.exit(0)

                case _:
                    print("[Warning] Невідома команда! Будь ласка, оберіть пункт від 0 до 5.")

        except ValueError as e:
            print(f"\n[Помилка введення даних]: {e}")
            print("Спробуйте виконати дію знову, будьте уважні при введенні чисел.")
        except Exception as e:
            print(f"\n[Критична помилка інтерфейсу]: {e}")


if __name__ == "__main__":
    run_menu()