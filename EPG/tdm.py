# -*- coding:utf-8 -*-
import asyncio
import datetime
import json
import os
from weakref import WeakKeyDictionary, WeakValueDictionary
import httpx

headers = {
    'Accept': 'application/json, text/javascript, */*',
    'Api-Language': 'zh_TW',
}


# Each asyncio.run starts a fresh batch of schedules.
_schedule_caches = WeakKeyDictionary()
_schedule_locks = WeakValueDictionary()


async def _get_schedule(channel_id, dt):
    loop = asyncio.get_running_loop()
    cache = _schedule_caches.setdefault(loop, {})
    key = (channel_id, dt)
    lock = _schedule_locks.setdefault((loop, key), asyncio.Lock())
    async with lock:
        if key in cache:
            return cache[key]
        data = await _fetch_schedule(channel_id, dt)
        if data:
            cache[key] = data
        return data


async def _fetch_schedule(channel_id, dt):
    url = f'https://www.tdm.com.mo/api/v1.0/program-list/{dt}?channelId={channel_id}'
    async with httpx.AsyncClient() as client:
        res = await client.get(url, headers=headers, timeout=8)
    res.raise_for_status()
    return res.json()['data']


async def get_epgs_tdm(channel, dt):
    epgs = []
    msg = ''
    success = 1
    channel_id = channel['id']
    channel_id0 = channel['id0']
    dt1 = dt + datetime.timedelta(days=1)
    try:
        next_data = await _get_schedule(channel_id0, dt1)
        starttime = datetime.datetime.strptime(next_data[0]['date'], '%Y-%m-%d %H:%M:%S')
        data = await _get_schedule(channel_id0, dt)
        for d in data[::-1]:
            title = d['title']
            endtime = starttime
            starttime = datetime.datetime.strptime(d['date'], '%Y-%m-%d %H:%M:%S')
            if d['slug']:
                async with httpx.AsyncClient() as client:
                    res = await client.get(f"https://www.tdm.com.mo/api/v1.0/program/{d['slug']}/details", headers=headers, timeout=8)
                res.raise_for_status()
                res.encoding = 'utf-8'
                j = json.loads(res.text)
                data0 = j['data']
                desc = (data0.get('content') or '') if data0 is not None else ''
            else:
                desc = ''
            epg = {
                'channel_id': channel_id,
                'starttime': starttime,
                'endtime': endtime,
                'title': title,
                'desc': desc
            }
            epgs.append(epg)
            # print(epg)
    except Exception as e:
        success = 0
        spidername = os.path.basename(__file__).split('.')[0]
        msg = 'spider-%s-%s' % (channel_id, e)
    ret = {
        'success': success,
        'epgs': epgs[::-1],
        'msg': msg,
        'ban': 0,
    }
    return ret


# if __name__ == '__main__':
#     epgs = await get_epgs_tdm({'id': 'tdm_1', 'name': '澳視澳門 Ch. 91', 'id0': '1', 'source': 'tdm'}, datetime.datetime.now().date())
