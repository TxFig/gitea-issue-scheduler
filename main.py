from argparse import ArgumentParser
from recurrent.event_parser import RecurringEvent
from datetime import datetime
from dateutil.rrule import rrule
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
    'yearly': 0,
    'monthly': 1,
    'weekly': 2,
    'daily': 3,
    'hourly': 4,
    'minutely': 5,
    'secondly': 6,
}

weekday_map = {
    'MO': MO,
    'TU': TU,
    'WE': WE,
    'TH': TH,
    'FR': FR,
    'SA': SA,
    'SU': SU,
}

params: RecurrentParams = recurrent.get_params() # type: ignore
print(params)

until = params.get("until")
until_datetime = None
if until:
    until_datetime = datetime.strptime(until, "%Y%m%d")

rule = rrule(
    freq=freq_map[params["freq"]], # type: ignore
    interval=params["interval"],
    
    byweekday= weekday_map.get(params.get("byday")) if params.get("bymonthday") else None,
    bymonthday=int(params.get("bymonthday")) if params.get("bymonthday") else None,
    byyearday= int(params.get("byyearday")) if params.get("byyearday") else None,
    bymonth=   int(params.get("bymonth")) if params.get("bymonth") else None,
    byhour=    int(params.get("byhour")) if params.get("byhour") else None,
    byminute=  int(params.get("byminute")) if params.get("byminute") else None,

    bysetpos=int(params.get("bysetpos")) if params.get("bysetpos") else None,
    byweekno=int(params.get("byweekno")) if params.get("byweekno") else None,

    until=until_datetime,
    dtstart=datetime.now(),
    count=params.get("count")
)

# TODO: handle exdate (exclude dates)
# TODO: decrease count after use
    # TODO: figure out how to store data about ongoing schedules
next_date = rule.after(datetime.now())
print(next_date)
