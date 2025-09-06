from argparse import ArgumentParser
from recurrent.event_parser import RecurringEvent
from datetime import datetime
from dateutil.rrule import rrulestr
from dateutil.rrule import MO, TU, WE, TH, FR, SA, SU
from typing import Literal, TypedDict


parser = ArgumentParser(
            prog="Issue Scheduler",
            description="Generates workflow file to create recurring issues")

parser.add_argument("text", help="Time text")
args = parser.parse_args()

recurrent = RecurringEvent()
result = recurrent.parse(args.text)

if not recurrent.is_recurring:
    parser.error("text must be recurring")


class RecurrentParams(TypedDict):
    byday: str
    bymonthday: str
    byyearday: str
    bymonth: str
    byhour: str
    byminute: str

    bysetpos: str
    byweekno: str

    interval: int
    freq: Literal["secondly"] |\
          Literal["minutely"] |\
          Literal["daily"]    |\
          Literal["weekly"]   |\
          Literal["monthly"]  |\
          Literal["yearly"]
    dtstart: str
    until: str
    count: int

    exrule: str
    exdate: list[datetime]


freq_map = {
    "yearly": 0,
    "monthly": 1,
    "weekly": 2,
    "daily": 3,
    "hourly": 4,
    "minutely": 5,
    "secondly": 6,
}

weekday_map = {
    "MO": MO,
    "TU": TU,
    "WE": WE,
    "TH": TH,
    "FR": FR,
    "SA": SA,
    "SU": SU,
}

params: RecurrentParams = recurrent.get_params() # type: ignore
print(params)

rule = rrulestr(recurrent.get_RFC_rrule())
# TODO: store start time of schedule for "count"

next_date = rule.after(datetime.now())
print(next_date)
