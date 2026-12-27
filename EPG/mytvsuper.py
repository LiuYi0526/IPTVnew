# -*- coding:utf-8 -*-
import httpx
import datetime

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'
    ' AppleWebKit/537.36 (KHTML, like Gecko)'
    ' Chrome/99.0.4844.82 Safari/537.36'
}


_HK = datetime.timezone(datetime.timedelta(hours=8))


async def get_epgs_mytvsuper(channel, offsets):
    today = datetime.datetime.now(_HK).date()
    day = datetime.timedelta(days=1)
    midnight = datetime.datetime.combine(today, datetime.time.min, _HK)
    start = midnight + min(offsets) * day
    stop = midnight + (max(offsets) + 1) * day
    # Broadcast days start at 06:00, so yesterday's early hours are in the preceding block.
    params = {
        'network_code': channel['id0'],
        'from': (start - day).strftime('%Y%m%d'),
        'to': (stop - day).strftime('%Y%m%d'),
        'platform': 'web',
    }
    try:
        async with httpx.AsyncClient() as client:
            res = await client.get('https://content-api.mytvsuper.com/v1/epg',
                                   params=params, timeout=8, headers=headers)
        res.raise_for_status()
        network = next((row for row in res.json() if row['network_code'] == channel['id0']), None)
        if network is None:
            raise ValueError('missing network')
        slots = {}
        issues = set()
        for block in network['item']:
            for item in block['epg']:
                try:
                    when = datetime.datetime.strptime(item['start_datetime'], '%Y-%m-%d %H:%M:%S')
                    slots[when.replace(tzinfo=_HK)] = item
                except (KeyError, TypeError, ValueError):
                    issues.add('invalid start time')

        epgs = []
        times = sorted(slots)
        for index, when in enumerate(times):
            if when >= stop:
                break
            end = times[index + 1] if index + 1 < len(times) else None
            if end is None:
                issues.add('missing next start')
                break
            if end <= start:
                continue
            item = slots[when]
            epgs.append({
                'channel_id': channel['id'],
                'starttime': max(start, when),
                'endtime': min(stop, end),
                'title': item.get('programme_title_tc') or item.get('programme_title_en'),
                'desc': item.get('episode_synopsis_tc') or '',
                'program_date': max(start, when).date(),
            })
        if epgs and (epgs[0]['starttime'] > start or epgs[-1]['endtime'] < stop):
            issues.add('incomplete date range')
        return dict(success=1, epgs=epgs, partial=bool(issues), msg=', '.join(sorted(issues)), ban=0)
    except Exception as exc:
        return dict(success=0, epgs=[], msg=f"spider-{channel['id']}-{type(exc).__name__}: {exc}", ban=0)


async def get_channels_mytvsuper():
    url = 'https://content-api.mytvsuper.com/v1/channel/list?platform=web'
    async with httpx.AsyncClient() as client:
        res = await client.get(url, headers=headers)
    res.raise_for_status()
    res_channels = res.json()['channels']
    channels = []
    for li in res_channels:
        name = li['name_tc']
        # name_en = li['name_en']
        cn = li['channel_no']
        # href = 'https://www.mytvsuper.com/tc/epg/%s/'%cn
        # logo = li['path'] if 'path' in li else ''
        id = li['network_code']
        # desc = ''
        channel = {
            'id': 'tvb_' + id,
            'name': name,
            'id0': id,
            'source': 'mytvsuper',
        }
        print(channel)
        channels.append(channel)
    return channels
