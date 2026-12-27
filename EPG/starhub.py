import httpx
import datetime
import asyncio
import logging
import time
import re


STARHUB_API_BASE = (
    "https://waf-starhub-metadata-api-p001.sh-ifs.com/v3.1/epg"
)
STARHUB_TIMEOUT = httpx.Timeout(30.0, connect=15.0)


def _create_starhub_client():
    # The upstream endpoint currently serves a self-signed certificate.
    return httpx.AsyncClient(verify=False, timeout=STARHUB_TIMEOUT)


def _natural_sort_key(value):
    return [
        int(part) if part.isdigit() else part.lower()
        for part in re.split(r'(\d+)', value)
    ]


def _format_program_title(resource):
    title = resource.get('title') or ''
    serie_title = resource.get('serie_title') or ''
    episode_number = resource.get('episode_number')

    if episode_number:
        episode_title = f'E{episode_number}'
        if serie_title:
            title = f'{episode_title} - {title}'
        else:
            title = f'{title} - {episode_title}'

    if serie_title:
        title = f'{serie_title} - {title}'

    rating = resource.get('rating') or ''
    if rating:
        title = f'{title}[{rating}]'
    return title


async def get_epgs_starhub(channel, dt):
    epgs = []
    msg = ''
    success = 1
    channel_id = channel['id']
    channel_id0 = channel['id0']
    date_str = dt.strftime("%Y%m%d")
    starttime = int(time.mktime(time.strptime(f"{date_str}000000", "%Y%m%d%H%M%S")))
    endtime = int(time.mktime(time.strptime(f"{date_str}235959", "%Y%m%d%H%M%S")))
    params = {
        "locale": "zh",
        "locale_default": "en_US",
        "device": "1",
        "limit": "500",
        "page": "1",
        "in_channel_id": channel_id0,
        "gt_end": str(starttime),
        "lt_start": str(endtime),
    }
    context = f'starhub channel={channel_id} date={dt}'
    retryable = True
    reason = 'network'
    try:
        async with _create_starhub_client() as client:
            res = await client.get(
                f"{STARHUB_API_BASE}/schedules",
                params=params,
            )
        status = res.status_code
        mime = res.headers.get('content-type', '').split(';')[0]
        context += f' status={status} Content-Type={mime} length={len(res.content)}'
        reason = 'redirect' if res.is_redirect else 'HTTP'
        retryable = status in (408, 429) or 500 <= status < 600
        res.raise_for_status()
        if not res.content.strip():
            reason = 'empty body'
            raise ValueError
        if 'html' in mime.lower() or res.content.lstrip().lower().startswith((b'<html', b'<!doctype html')):
            reason = 'HTML'
            raise ValueError
        reason = 'invalid JSON'
        data = res.json()
        reason = 'invalid resources'
        resources = data['resources']
        if not isinstance(resources, list):
            raise TypeError
        logging.info('%s resources=%d', context, len(resources))
        if not resources:
            logging.warning('%s empty resources', context)
        reason = 'invalid schedule'
        for resource in resources:
            if resource.get('metatype') == 'Schedule':
                title = _format_program_title(resource)
                description = resource.get('description') or ''

                start_time = datetime.datetime.fromtimestamp(resource.get('start')).astimezone(datetime.timezone(datetime.timedelta(hours=8)))
                end_time = datetime.datetime.fromtimestamp(resource.get('end')).astimezone(datetime.timezone(datetime.timedelta(hours=8)))
                epg = {
                    'channel_id': channel_id,
                    'starttime': start_time,
                    'endtime': end_time,
                    'title': title,
                    'desc': description
                }
                epgs.append(epg)
                # print(epg)
    except Exception as e:
        success = 0
        msg = f'{context} {reason} {type(e).__name__}'
        logging.warning('%s', msg)
    ret = {
        'success': success,
        'epgs': epgs,
        'msg': msg,
        'retryable': retryable,
        'ban': 0
    }
    return ret


async def get_channels_starhub():
    channels = []
    params = {
        "locale": "zh",
        "locale_default": "en_US",
        "device": "1",
        "limit": "150",
        "page": "1"
    }
    async with _create_starhub_client() as client:
        res = await client.get(
            f"{STARHUB_API_BASE}/channels",
            params=params,
        )
    res.raise_for_status()
    data = res.json()
    for resource in data.get('resources', []):
        if resource.get('metatype') == 'Channel':
            channel_api_id = resource['id']
            number = resource['number']
            channel = {
                'id': f'starhubtvplus_{number}',
                'name': resource["title"],
                'id0': channel_api_id,
                'source': 'starhub'
            }
            channels.append(channel)
    channels.sort(key=lambda channel: _natural_sort_key(channel['id']))
    for channel in channels:
        print(channel)
    return channels


if __name__ == '__main__':
    asyncio.run(get_channels_starhub())
    # asyncio.run(get_epgs_starhub({'id': 'starhub_d440ee6e-6f9a-4d78-b37b-5be89051145a', 'name': 'Phoenix InfoNews Channel HD', 'id0': 'd440ee6e-6f9a-4d78-b37b-5be89051145a', 'source': 'starhub'}, dt=datetime.datetime.now()))
