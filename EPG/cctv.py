import httpx
import re
import datetime
import json
from bs4 import BeautifulSoup

_BEIJING = datetime.timezone(datetime.timedelta(hours=8))


def merge_cctv_midnight(epgs):
    """Merge consecutive fragments of one channel after all dates are fetched."""
    merged = []
    for epg in epgs:
        start = epg['starttime']
        if merged and start.astimezone(_BEIJING).time() == datetime.time.min:
            prev = merged[-1]
            if (prev['endtime'] == start
                    and prev['channel_id'] == epg['channel_id']
                    and epg['title'] and prev['title'] == epg['title']
                    and epg.get('tpc') and prev.get('tpc') == epg['tpc']):
                prev['endtime'] = epg['endtime']
                continue
        merged.append(epg.copy())
    return merged


async def get_epgs_cctv(channel, dt):
    epgs = []
    msg = ''
    success = 1
    need_date = dt.strftime('%Y%m%d')
    channel_id = channel['id']
    channel_id0 = channel['id0']
    url = 'http://api.cntv.cn/epg/epginfo?c=%s&serviceId=shiyi&d=%s' % (channel_id0, need_date)
    try:
        async with httpx.AsyncClient() as client:
            res = await client.get(url, timeout=10)
        res.raise_for_status()
        programs = res.json()
        prog_lists = programs[channel_id0]["program"]
        for prog_list in prog_lists:
            title = prog_list["t"]
            starttime = datetime.datetime.fromtimestamp(prog_list["st"])
            endtime = datetime.datetime.fromtimestamp(prog_list["et"])
            epg = {
                'channel_id': channel_id,
                'starttime': starttime,
                'endtime': endtime,
                'title': title,
                'tpc': prog_list.get('tpc'),
                'desc': ''
            }
            epgs.append(epg)
        # The daily feed cuts the last programme off one minute before midnight.
        if epgs and epgs[-1]['endtime'].astimezone(_BEIJING).time() == datetime.time(23, 59):
            epgs[-1]['endtime'] += datetime.timedelta(minutes=1)
    except Exception as e:
        success = 0
        msg = 'spider-%s-%s' % (channel_id, e)
    ret = {
        'success': success,
        'epgs': epgs,
        'msg': msg,
        'last_program_date': dt,
        'ban': 0,
    }
    return ret


async def get_channels_cctv():
    channels = []
    async with httpx.AsyncClient() as client:
        res = await client.get('https://tv.cctv.com/epg/index.shtml')
    res.raise_for_status()
    res.encoding = 'utf-8'
    soup = BeautifulSoup(res.text, 'html.parser')
    lis = soup.select('div.channel_con > div > ul > li')
    need_date = datetime.datetime.now().strftime('%Y%m%d')
    for li in lis:
        id = li.select('img')[0].attrs['title'].strip()
        # logo = 'http://' + li.select('img')[0].attrs['src'].strip()
        url_info = 'http://api.cntv.cn/epg/getEpgInfoByChannelNew?c=%s&serviceId=tvcctv&d=%s&t=jsonp&cb=set' % (id, need_date)
        async with httpx.AsyncClient() as client:
            res = await client.get(url_info, timeout=5)
        res.raise_for_status()
        res.encoding = 'utf-8'
        research = re.search('"channelName":"(.+?)".+?"lvUrl":"(.+?)"', res.text)
        name = research.group(1)
        # url = research.group(2)
        channel = {
            'id': 'cctv_' + id,
            'name': name,
            'id0': id,
            'source': 'cctv'
        }
        channels.append(channel)
        print(channel)
    return channels


# await get_channels_cctv()
# await get_epgs_cctv({'id': 'cctv_cctv8k', 'name': 'CCTV-8K', 'id0': 'cctv8k', 'source': 'cctv'}, datetime.datetime.now())
