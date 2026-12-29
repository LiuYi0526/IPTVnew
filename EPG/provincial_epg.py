"""Shared time, response and cache helpers for provincial XMLTV providers."""
import asyncio
import datetime
import time

import httpx

BEIJING = datetime.timezone(datetime.timedelta(hours=8))
DAY = datetime.timedelta(days=1)


def day_start(dt):
    return datetime.datetime.combine(dt, datetime.time(), BEIJING)


def local_time(value):
    result = datetime.datetime.fromisoformat(value)
    return result.replace(tzinfo=BEIJING) if result.tzinfo is None else result.astimezone(BEIJING)


def timestamp(value):
    return datetime.datetime.fromtimestamp(float(value), BEIJING)


async def download(url, **kwargs):
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(url, **kwargs)
        response.raise_for_status()
        return response.text


class ResponseCache:
    """Share successful downloads, including concurrent requests in one event loop."""

    def __init__(self, ttl):
        self.ttl = ttl
        self.loop = None
        self.entries = {}

    async def get(self, key, loader):
        loop = asyncio.get_running_loop()
        if self.loop is not loop:
            self.entries.clear()
            self.loop = loop
        now = time.monotonic()
        self.entries = {k: v for k, v in self.entries.items() if v[0] > now}
        if key not in self.entries:
            self.entries[key] = (now + self.ttl, loop.create_task(loader()))
        entry = self.entries[key]
        try:
            return await entry[1]
        except BaseException:
            if self.entries.get(key) is entry:
                self.entries.pop(key, None)
            raise


def programmes(rows, convert, channel, dt):
    """Filter by start date so adjacent day requests never duplicate midnight rows."""
    if not isinstance(rows, list):
        raise ValueError('Expected a programme list')
    start = day_start(dt)
    end = start + DAY
    items = []
    invalid = 0
    for row in rows:
        try:
            item = convert(row)
            if item is None:
                continue
            title, begin, stop = item
            if not isinstance(title, str) or not title.strip() or stop <= begin:
                raise ValueError('Invalid programme title or interval')
            items.append((title.strip(), begin, stop))
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError, OSError):
            invalid += 1
    # Normalize the full schedule before selecting a day (important for Shanxi).
    items.sort(key=lambda item: (item[1], -item[2].timestamp()))
    result = []
    for title, begin, stop in items:
        if result and result[-1]['starttime'] == begin:
            continue
        if result and result[-1]['endtime'] > begin:
            result[-1]['endtime'] = begin
        result.append(dict(channel_id=channel['id'], title=title, desc='',
                           starttime=begin, endtime=stop))
    result = [item for item in result if start <= item['starttime'] < end]
    return dict(success=int(not invalid or bool(result)), epgs=result,
                msg=f'Skipped {invalid} malformed programme rows' if invalid else '',
                ban=0, partial=bool(invalid))


def failure(channel, dt, error):
    return dict(success=0, epgs=[], ban=0,
                msg=f"spider-{channel['id']}-{dt}-{type(error).__name__}: {error}")
