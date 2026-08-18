"""
Модуль бізнес-логіки системи запису на прийом до приватної клініки.

Містить:
    - Enum DoctorSpecialty
    - dataclass PatientRecord (медична картка пацієнта)
    - ієрархію класів Appointment -> Consultation, Procedure (поліморфізм)
    - клас ClinicRegistry (композиція) - реєстр клініки з персистентністю
      (JSON-конфігурація, Pickle-бекап, CSV-звіт)
"""

import pickle
import csv
import json
import os
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


# ---------------------------------------------------------------------------
# Enum спеціальностей лікарів
# ---------------------------------------------------------------------------
class DoctorSpecialty(Enum):
    THERAPIST = "Терапевт"
    CARDIOLOGIST = "Кардіолог"
    DERMATOLOGIST = "Дерматолог"
    SURGEON = "Хірург"
    DENTIST = "Стоматолог"
    NEUROLOGIST = "Невролог"


# ---------------------------------------------------------------------------
# Медична картка пацієнта (dataclass)
# ---------------------------------------------------------------------------
@dataclass
class PatientRecord:
    full_name: str      # ПІБ пацієнта
    age: int            # Вік
    blood_type: str     # Група крові, наприклад "II(A) Rh+"


# ---------------------------------------------------------------------------
# Базовий клас запису на прийом
# ---------------------------------------------------------------------------
class Appointment:
    """Базовий клас для будь-якого запису на прийом у клініці."""

    def __init__(self, appointment_id, patient: PatientRecord, doctor_name: str,
                 specialty: DoctorSpecialty, appointment_time: datetime, base_price: float):
        self.appointment_id = appointment_id
        self.patient = patient
        self.doctor_name = doctor_name
        self.specialty = specialty
        self.appointment_time = appointment_time
        self._base_price = base_price          # захищений атрибут - базова ціна

    def calculate_cost(self) -> float:
        """Базовий розрахунок вартості. Перевизначається у нащадках (поліморфізм)."""
        return self._base_price

    def record_type(self) -> str:
        return "Запис"

    def __lt__(self, other: "Appointment") -> bool:
        """Дозволяє сортувати записи за часом прийому (sorted(), list.sort())."""
        return self.appointment_time < other.appointment_time

    def __str__(self):
        return (f"[{self.appointment_id}] {self.appointment_time:%d.%m.%Y %H:%M} - "
                f"{self.patient.full_name} до {self.doctor_name} "
                f"({self.specialty.value}), {self.record_type()}, "
                f"вартість: {self.calculate_cost():.2f} грн")


# ---------------------------------------------------------------------------
# Нащадок: Консультація
# ---------------------------------------------------------------------------
class Consultation(Appointment):
    """Консультація лікаря. Для повторних візитів діє знижка."""

    REPEAT_VISIT_DISCOUNT = 0.5  # знижка 50% для повторного візиту

    def __init__(self, appointment_id, patient, doctor_name, specialty,
                 appointment_time, base_price, is_repeat_visit=False):
        super().__init__(appointment_id, patient, doctor_name, specialty,
                          appointment_time, base_price)
        self.is_repeat_visit = is_repeat_visit

    def calculate_cost(self) -> float:
        cost = self._base_price
        if self.is_repeat_visit:
            cost *= self.REPEAT_VISIT_DISCOUNT
        return cost

    def record_type(self) -> str:
        return "Повторна консультація" if self.is_repeat_visit else "Первинна консультація"


# ---------------------------------------------------------------------------
# Нащадок: Процедура
# ---------------------------------------------------------------------------
class Procedure(Appointment):
    """Медична процедура. Вартість залежить від тривалості."""

    SURCHARGE_PER_HALF_HOUR = 200.0  # грн за кожні 30 хв понад базову тривалість

    def __init__(self, appointment_id, patient, doctor_name, specialty,
                 appointment_time, base_price, procedure_name, duration_minutes):
        super().__init__(appointment_id, patient, doctor_name, specialty,
                          appointment_time, base_price)
        self.procedure_name = procedure_name
        self.duration_minutes = duration_minutes

    def calculate_cost(self) -> float:
        extra_blocks = self.duration_minutes // 30
        return self._base_price + extra_blocks * self.SURCHARGE_PER_HALF_HOUR

    def record_type(self) -> str:
        return f"Процедура ({self.procedure_name}, {self.duration_minutes} хв)"


# ---------------------------------------------------------------------------
# Менеджер (композиція) - реєстр клініки
# ---------------------------------------------------------------------------
class ClinicRegistry:
    """Керує колекцією записів на прийом, налаштуваннями та звітністю."""

    def __init__(self):
        self._appointments = []
        self.config = {}

    # --- Робота з записами -------------------------------------------------
    def add_appointment(self, appointment: Appointment):
        self._appointments.append(appointment)

    def get_all_appointments(self):
        return list(self._appointments)

    def get_sorted_appointments(self):
        """Повертає записи, відсортовані за часом прийому (використовує __lt__)."""
        return sorted(self._appointments)

    def count(self) -> int:
        return len(self._appointments)

    # --- 1. Зовнішні налаштування (JSON) ------------------------------------
    def load_config(self, filepath="config.json"):
        with open(filepath, "r", encoding="utf-8") as f:
            self.config = json.load(f)
        print(f"[System] Налаштування завантажено. Клініка: '{self.config.get('clinic_name')}', "
              f"ліміт записів на сторінці: {self.config.get('max_records_per_page')}")

    # --- 2. Повний бекап системи (Pickle) -----------------------------------
    def save_system_state(self, filepath="clinic_backup.pkl"):
        with open(filepath, "wb") as f:
            pickle.dump(self._appointments, f)
        print(f"[System] Стан системи ({len(self._appointments)} записів) "
              f"успішно законсервовано у: {os.path.abspath(filepath)}")

    def load_system_state(self, filepath="clinic_backup.pkl"):
        try:
            with open(filepath, "rb") as f:
                self._appointments = pickle.load(f)
            print(f"[System] Відновлено записів: {len(self._appointments)}")
        except FileNotFoundError:
            print("[Error] Файл резервної копії не знайдено.")

    # --- 3. Табличний звіт (CSV) --------------------------------------------
    def export_schedule_report(self, filepath="schedule_report.csv"):
        with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow([
                "ID запису", "ПІБ пацієнта", "Вік", "Група крові",
                "Лікар", "Спеціальність", "Тип запису",
                "Дата та час", "Вартість (грн)"
            ])
            for a in self.get_sorted_appointments():
                writer.writerow([
                    a.appointment_id,
                    a.patient.full_name,
                    a.patient.age,
                    a.patient.blood_type,
                    a.doctor_name,
                    a.specialty.value,
                    a.record_type(),
                    a.appointment_time.strftime("%d.%m.%Y %H:%M"),
                    f"{a.calculate_cost():.2f}",
                ])
        print(f"[System] Звіт розкладу успішно експортовано у: {os.path.abspath(filepath)}")
