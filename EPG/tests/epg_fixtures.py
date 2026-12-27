import datetime as dt
from contextlib import contextmanager
from unittest.mock import patch

import httpx


DAY = dt.date(2026, 12, 27)
CHANNEL = dict(id='test', id0='6744')


@contextmanager
def replies(*items, method='get'):
    with patch('httpx.AsyncClient') as mock:
        request = getattr(mock.return_value.__aenter__.return_value, method)
        request.side_effect = items
        yield request


def response(data=None, status=200, body=None):
    return httpx.Response(status, request=httpx.Request('GET', 'https://example.org'),
                          json=data, content=body)
