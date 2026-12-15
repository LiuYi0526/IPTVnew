import datetime

import pytz


_BEIJING_TZ = pytz.timezone('Asia/Shanghai')


async def get_epgs_static(channel, offsets):
    """Repeat the configured title in slots starting at Beijing midnight."""
    title = channel.get('epg_title')
    slot_hours = channel.get('slot_hours')
    if (
        not isinstance(title, str) or not title.strip()
        or type(slot_hours) is not int or not 1 <= slot_hours <= 24
    ):
        return {
            'success': False,
            'msg': 'Static EPG requires epg_title and integer slot_hours (1-24)',
            'retryable': False,
        }

    today = datetime.datetime.now(_BEIJING_TZ).date()
    epgs = []
    for offset in offsets:
        day = today + datetime.timedelta(days=offset)
        midnight = _BEIJING_TZ.localize(
            datetime.datetime.combine(day, datetime.time.min),
        )
        for hour in range(0, 24, slot_hours):
            epgs.append({
                'channel_id': channel['id'],
                'starttime': midnight + datetime.timedelta(hours=hour),
                'endtime': midnight + datetime.timedelta(hours=min(hour + slot_hours, 24)),
                'title': title,
                'desc': '',
            })
    return {'success': True, 'epgs': epgs}
