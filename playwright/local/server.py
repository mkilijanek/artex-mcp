from runtime import serve
from worker import run


async def analyze(operation, data):
    if len(data) > 1024**2:
        raise ValueError('HTML exceeds 1 MiB')
    result = await run(data, ['/usr/local/bin/python', '/app/render.py'], 25)
    return result[operation]


serve('playwright-local', {'playwright_headings': 'Read visible headings from staged HTML.',
                           'playwright_layout': 'Measure a local HTML document at 1280x720.'},
      analyze, binary=True)
