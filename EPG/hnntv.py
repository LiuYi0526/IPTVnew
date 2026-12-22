# -*- coding:utf-8 -*-
import datetime

import httpx

MENU_URL = 'https://www.hnntv.cn/mi4-web/tv/get_menu_list_by_date'


async def get_epgs_hnntv(channel, dt=None):
    epgs = []
    msg = ''
    success = 1
    channel_id = channel['id']
    dt = dt or datetime.date.today()
    params = {'chanel_id': channel['id0'], 'date': str(dt), 'days': 1, 'wbId': 1}
    try:
        async with httpx.AsyncClient() as client:
            res = await client.get(MENU_URL, params=params, timeout=10)
        res.raise_for_status()
        payload = res.json()
        if payload['code'] != 0:
            raise ValueError(f"{payload['code']}: {payload.get('msg')}")
        data = payload['data']
        if data['date'] != str(dt):
            raise ValueError(f"Expected {dt}, got {data['date']}")
        for item in data['list']:
            starttime = datetime.datetime.combine(dt, datetime.time.fromisoformat(item['start_hhmiss']))
            endtime = datetime.datetime.combine(dt, datetime.time.fromisoformat(item['end_hhmiss']))
            if endtime < starttime:
                endtime += datetime.timedelta(days=1)
            epgs.append({
                'channel_id': channel_id,
                'starttime': starttime,
                'endtime': endtime,
                'title': item['menu_name'],
                'desc': '',
            })
    except Exception as e:
        success = 0
        msg = f'spider-{channel_id}-{dt}-{type(e).__name__}: {e}'
    ret = {
        'success': success,
        'epgs': epgs,
        'msg': msg,
        'ban': 0,
    }
    return ret
