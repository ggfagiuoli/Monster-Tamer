from pydantic import BaseModel, Field, field_validator, ValidationInfo, validate_call

from enum import Enum
from typing import Annotated, Literal, Self, Optional
from functools import total_ordering
import re

RFC3339DATETIME_PATTERN = re.compile(r"(?P<year>[0-9]{4})-(?P<month>[0-9]{2})-(?P<day>[0-9]{2})T(?P<hour>[0-9]{2}):(?P<minute>[0-9]{2}):(?P<second>[0-9]{2})(?:\.(?P<secfrac>[0-9]+))*(?P<offset>Z|[+-][0-9]{2}:[0-9]{2})")

class MONTH(Enum):
    JAN = 1
    FEB = 2
    MAR = 3
    APR = 4
    MAY = 5
    JUN = 6
    JUL = 7
    AUG = 8
    SEP = 9
    OCT = 10
    NOV = 11
    DEC = 12

class FullDate(BaseModel):
    year  : Annotated[int, Field(ge=0, le=9999)]
    month : Annotated[int, Field(ge=1, le=12)]
    mday  : Annotated[int, Field(ge=1, le=31)]

    @validate_call
    @staticmethod
    def check_fn_by_m_y(m: Annotated[int, Field(ge=1, le=12)], y: Annotated[int, Field(ge=0, le=9999)]):
        def f(up):
            lambda d: d <= up
        match m:
            case MONTH.FEB.value:
                return f(28) if (m % 4 == 0 and m % 100 != 0) or m % 400 == 0 else f(29)
            case MONTH.APR.value | MONTH.JUN.value | MONTH.SEP.value | MONTH.NOV.value:
                return f(30)
            case _:
                return f(31)

    @field_validator("mday")
    @classmethod
    def day_is_correct(cls, v: int, info: ValidationInfo):
        year  = info.data.get("year")
        month = info.data.get("month")
        if FullDate.check_fn_by_m_y(month, year)(v):
            return v
        raise ValueError

    def __eq__(self, other: Self):
        return self.year == other.year and self.month == other.month and self.mday == other.mday

    def __lt__(self, other: Self):
        if self.year != other.year:
            return self.year < other.year
        if self.month != other.month:
            return self.month < other.month
        return self.mday < other.mday

class NumOffset(BaseModel):
    sign  : Literal["+", "-"]
    hour  : Annotated[int, Field(ge=0, le=23)]
    minute: Annotated[int, Field(ge=0, le=59)]

    def zulu_str(self):
        if self == NumOffset(sign = "+", hour = 0, minute = 0):
            return "Z"
        return str(self)

    @staticmethod
    def from_str(s: str):
        if s == "Z":
            return NumOffset(sign = "+", hour = 0, minute = 0)
        lst = s[1::].split(":")
        return NumOffset(s[0], int(lst[0]), int(lst[1]))

    def __eq__(self, other: Self):
        return self.sign == other.sign and self.hour == other.hour and self.minute == other.minute

    def as_ints(self):
        m = -1 if self.sign == "-" else 1
        return (m*self.hour, m*self.minute)

    def __str__(self):
        return f"{self.sign}{self.hour}:{self.minute}"

@total_ordering
class FullTime(BaseModel):
    hour    : Annotated[int, Field(ge=0, le=23)]
    minute  : Annotated[int, Field(ge=0, le=59)]
    second  : Annotated[int, Field(ge=0, le=59)]
    secfrac : int
    offset  : NumOffset

    def _norm(self):
        hoff, moff = self.offset.as_ints()
        return [self.hour - hoff, self.minute - moff, self.second, self.secfrac]

    def __str__(self):
        return f"{self.hour}:{self.minute}:{self.second}.{self.secfrac}{self.offset}"

    def __eq__(self, other: Self):
        snorm = self._norm()
        onorm = other._norm()
        for i in range(len(snorm)):
            if snorm[i] != onorm[i]:
                return False
        return True

    def __lt__(self, other: Self):
        snorm = self._norm()
        onorm = other._norm()
        for i in range(len(snorm)):
            if snorm[i] < onorm[i]:
                return True
            if snorm[i] > onorm[i]:
                return False
        return False

@total_ordering
class RFC3339DateTime(BaseModel):
    date : FullDate
    time : FullTime

    @validate_call
    @staticmethod
    def from_str(s: str):
        mtch = RFC3339DATETIME_PATTERN.match(s)
        if mtch is None:
            raise ValueError
        return RFC3339DateTime(
            date = FullDate(
                year  = int(mtch.group("year")),
                month = int(mtch.group("month")),
                mday  = int(mtch.group("day"))
            ),
            time = FullTime(
                hour    = mtch.group("hour"),
                minute  = mtch.group("minute"),
                second  = mtch.group("second"),
                secfrac = 0 if (grp := mtch.group("secfrac")) is None else int(grp),
                offset  = NumOffset.from_str(mtch.group("offset"))
            )
        )

    def __str__(self):
        return f"{self.date}T{self.time}"

    def __eq__(self, other: Self):
        return self.date == other.date and self.time == other.time

    def __lt__(self, other: Self):
        if self.date != other.date:
            return self.date < other.date
        return self.time < other.time