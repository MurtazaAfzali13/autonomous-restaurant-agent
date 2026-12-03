import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberFormat
from pydantic import BaseModel, field_validator

from app.config import DEFAULT_PHONE_REGION

YES_ANSWERS = ("yes", "y", "confirm", "بله", "آره", "تایید")


def is_yes(value: object) -> bool:
    return str(value).strip().lower() in YES_ANSWERS


class CheckoutDetails(BaseModel):
    phone: str
    address: str
    note: str = ""

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        try:
            num = phonenumbers.parse(v.strip(), DEFAULT_PHONE_REGION)
        except NumberParseException:
            raise ValueError("شماره تلفن اشتباه است.")
        if not phonenumbers.is_valid_number(num):
            raise ValueError("شماره تلفن اشتباه است.")
        return phonenumbers.format_number(num, PhoneNumberFormat.E164)  # مثلاً +93791234567

    @field_validator("address")
    @classmethod
    def _address(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 10:
            raise ValueError("آدرس باید کامل و دقیق باشد (حداقل ۱۰ کاراکتر).")
        if len(v) > 300:
            raise ValueError("آدرس بیش از حد طولانی است.")
        return v

    @field_validator("note")
    @classmethod
    def _note(cls, v: str) -> str:
        v = v.strip()
        if len(v) > 200:
            raise ValueError("توضیحات حداکثر ۲۰۰ کاراکتر است.")
        return v