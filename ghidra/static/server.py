from runtime import serve
from worker import run


async def analyze(operation, data):
    if not data.startswith((b'\x7fELF', b'MZ')):
        raise ValueError('Expected ELF or PE')
    result = await run(data, ['/opt/ghidra/support/analyzeHeadless', '{workspace}', 'job',
                              '-import', 'input', '-noanalysis', '-max-cpu', '2',
                              '-scriptPath', '/app', '-postScript', 'Inventory.java',
                              '-deleteProject'], 90)
    return result[operation]


serve('ghidra-static', {'ghidra_program': 'Read ELF or PE metadata with Ghidra Headless.',
                        'ghidra_memory_map': 'List memory blocks and sizes after import.'},
      analyze, binary=True)
