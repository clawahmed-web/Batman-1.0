"""Three repeatable text checks on an isolated Ollama server. No external API."""
import json
from pathlib import Path
import re
import time
import unicodedata

import httpx
from providers.llm_openai import OpenAICompatLLM

URL = 'http://127.0.0.1:11434'
MODEL = 'qwen3:4b'


def normalize(value):
    return ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in value)


def exercise():
    with httpx.Client(base_url=URL, trust_env=False, timeout=10) as client:
        installed = client.get('/api/tags').raise_for_status().json()['models']
        details = next(m for m in installed if m['name'] == MODEL)
        version = client.get('/api/version').raise_for_status().json()['version']
    engine = OpenAICompatLLM({'base_url': URL + '/v1', 'model': MODEL, 'tools': False})
    evidence = {'model': MODEL, 'digest': details['digest'], 'ollama': version,
                'provider': type(engine).__name__, 'audio': False, 'tests': [],
                'retries': []}
    cases = [
        ('en', [], 'Compute 19 + 23. Reply with only the number.', r'(?<!\d)42(?!\d)'),
        ('ar', [], 'ما عاصمة مصر؟ أجب بكلمة عربية واحدة فقط.', r'(?:ال)?قاهر[ةه]'),
        ('context', [{'role':'user','content':'My project code is LIME-27.'},
                     {'role':'assistant','content':'Understood.'}],
         'What is my project code? Return the code alone.', r'\bLIME-27\b')]
    for trial in range(1, 4):
        for name, history, prompt, expected in cases:
            messages = [*history, {'role':'user','content':prompt + ' /no_think'}]
            start = time.monotonic()
            answer = ''
            calls = []
            for attempt in range(1, 3):
                try:
                    answer, calls = engine.complete(messages, timeout=360, temperature=0)
                    break
                except httpx.ReadTimeout:
                    retry = dict(run=trial, case=name, attempt=attempt,
                                 seconds=round(time.monotonic()-start, 3),
                                 error='ReadTimeout')
                    evidence['retries'].append(retry)
                    Path('qwen.json').write_text(json.dumps(evidence, ensure_ascii=False,
                                                           indent=2), encoding='utf-8')
                    print({'retrying': retry}, flush=True)
                    if attempt == 2:
                        raise
                    time.sleep(2)
            answer = re.sub(r'<think>.*?</think>', '', answer, flags=re.S).strip()
            ok = not calls and bool(re.search(expected, normalize(answer), re.I))
            result = dict(run=trial, case=name, reply=answer[:250], passed=ok,
                          seconds=round(time.monotonic()-start, 3))
            print(result, flush=True)
            evidence['tests'].append(result)
            Path('qwen.json').write_text(json.dumps(evidence, ensure_ascii=False,
                                                   indent=2), encoding='utf-8')
    if not all(t['passed'] for t in evidence['tests']):
        raise RuntimeError('Check the failing model responses in qwen.json')


if __name__ == '__main__':
    exercise()
