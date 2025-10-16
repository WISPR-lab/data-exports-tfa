# -----------------------------------------------------
#                   DATETIME UTILS
# -----------------------------------------------------

from typing import Union
from dateutil import parser
from datetime import datetime
import pandas as pd
import re
import pytz
import logging

JAN_1_2000_UNIX = 946702800
JAN_1_2050_UNIX = 2524608000




def extract_dates(df: pd.DataFrame, 
                  timestamp_regex: list, 
                  multiple_dates: str = 'newest',
                  fuzzy: bool = True,
                  default_tz: str = 'UTC',
                ) -> pd.DataFrame:
    
    # Compile regex patterns once
    compiled_patterns = [re.compile(regex, re.IGNORECASE) for regex in timestamp_regex]

    # Filter rows that match any timestamp regex
    match_any_pattern = lambda x: any(pattern.search(x) for pattern in compiled_patterns)
    df['is_time_field'] = df['attribute'].apply(match_any_pattern)

    parse_valid_date = lambda row: parse_date(row['value'], fuzzy, default_tz) if row['is_time_field'] else pd.NA
    df['parsed_ts'] = df.apply(parse_valid_date, axis=1)

    def get_group_ts(group):
        valid_timestamps = group.dropna()
        if not valid_timestamps.empty:
            if multiple_dates == 'newest':
                return valid_timestamps.max()
            elif multiple_dates == 'oldest':
                return valid_timestamps.min()
        return pd.NA
    
    group_timestamps = df.groupby('entity_id')['parsed_ts'].transform(get_group_ts)
    #df['timestamp'] = group_timestamps
    df['timestamp_UTC'] = group_timestamps.apply(convert_to_utc)


    return df[['path', 'entity_id', 'timestamp_UTC', 'attribute', 'value']]


# - - - - - - - - - - - - - - - - - -

def convert_to_utc(timestamp):
        if pd.isna(timestamp):
            return pd.NA
        if timestamp.tzinfo is not None and timestamp.tzinfo != pytz.UTC:
            timestamp = timestamp.astimezone(pytz.UTC)
        return timestamp.replace(tzinfo=None)

def parse_date(date_str: str, fuzzy=True, default_timezone='UTC', fail_action='ignore') -> datetime:
    date_str = str(date_str).strip()
    try:
        # Check if the date_str is a Unix timestamp
        if date_str.isdigit(): 
            if int(date_str) in range(JAN_1_2000_UNIX, JAN_1_2050_UNIX):  # Unix timestamps for 1-1-2000 and 1-1-2050
                #logging.debug(f"date_str is a digit: {date_str}")
                return datetime.fromtimestamp(int(date_str), tz=pytz.timezone(default_timezone))
            raise ValueError("Not a valid Unix timestamp")
        else:
            default_datetime = datetime.now().replace(day=1, month=1, year=2000, hour=0, minute=0, second=0, microsecond=0, tzinfo=pytz.timezone(default_timezone))
            date = parser.parse(date_str, fuzzy=fuzzy, default=default_datetime)
            #logging.debug(f"date: {date}")
            if date.tzinfo is None:
                date = date.replace(tzinfo=pytz.timezone(default_timezone))
        return date
    except Exception as e:  
        if fail_action == 'raise':
            raise ValueError("Invalid date format")
        elif fail_action == 'ignore':
            logging.debug(f"Ignore -- Failed to parse date: {date_str} -- {e}")
            # logging.debug(f"Error: {e}")
            #traceback.print_exc()
            return None
        else:
            raise ValueError("Invalid fail_action")


# - - - - - - - - - - - - - - - - - -


def is_valid_date(date_str: str, fuzzy=True) -> bool:
    return parse_date(date_str, fuzzy) is not None

# - - - - - - - - - - - - - - - - - -

def get_tzinfo(date: Union[str, datetime], fuzzy=True) -> str:
    if not isinstance(date, datetime):
        date = parse_date(date, fuzzy, fail_action='raise')
    return date.tzinfo




#  ------------- OLD VERSION ------------- 
#
# def extract_dates(df: pd.DataFrame, 
#                   timestamp_regex: list = timestamp_regex, 
#                   multiple_dates: str = 'newest',
#                   fuzzy: bool = True,
#                   default_tz: str = 'UTC',
#                 ) -> pd.DataFrame:
#     df['timestamp'] = pd.NA

#     for i in range(df.entity_id.max()):
#         entry = df[df.entity_id == i]

#         timestamp_pairs = [
#             (k, parse_date(v, fuzzy, default_tz)) \
#             for (k, v) in list(zip(entry['attribute'], entry['value'])) \
#             if any([re.search(regex, k, re.IGNORECASE) for regex in timestamp_regex])
#         ]
#         timestamp_pairs = [(k,v) for (k,v) in timestamp_pairs if v is not None]

#         timestamp = pd.NA
#         try:
#             if len(timestamp_pairs) > 0:
#                 if multiple_dates == 'newest':
#                     timestamp = max(timestamp_pairs, key=lambda x: x[1])[1]
#                 elif multiple_dates == 'oldest':
#                     timestamp = min(timestamp_pairs, key=lambda x: x[1])[1]
#                 else:
#                     timestamp = timestamp_pairs[0][1]
#         except Exception as e:
#             print(f"\nError in entry {i}:")
#             pprint(timestamp_pairs)
#             raise e
#         df.loc[df.entity_id == i, 'timestamp'] = timestamp
#         df = df[['path', 'entity_id', 'timestamp', 'attribute', 'value']]
#     return df