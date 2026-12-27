import aiohttp

from .constants import FUN_CATEGORIES, TEGX

typespeak = 'polit'


def is_english_text(text):
    try:text = str(text.lower())
    except:return False
    for x in TEGX:
        if x in text:return True
    return False

async def get_fun_api(category):
    url = 'https://l8pStudio.ir/apis-loop/api-fun.php'
    cat = FUN_CATEGORIES.get(category,category)
    payload = {'category':cat}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url,json=payload,timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status == 200:
                    data = await response.json(content_type=None)
                    if data.get('status') is True:
                        return data.get('data',{}).get('content')
    except:pass
    return None

async def translate_text(text,target_lang):
    url = 'https://payam-coder.ir/tansl/'
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url,params={'text':text,'lang':target_lang},timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status == 200:
                    return await response.json(content_type=None)
    except:pass
    return None

async def get_answer(command,tip_ans=0,sp_type=None):
    step = False
    if not command or not str(command).strip():return False
    # سرور سخنگو برای متن بالای ۱KB خطای 413 می‌دهد؛ متن بلند را در مرز کاراکتر کوتاه کن تا تماس هدر نرود
    encoded = str(command).encode('utf-8')
    if len(encoded) > 900:command = encoded[:900].decode('utf-8',errors='ignore')
    url = 'https://l8pStudio.ir/apis-loop/api-speaker.php'
    if not sp_type:sp_type = typespeak
    payload = {'maqam':tip_ans,'type_speak':sp_type,'text':command}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url,json=payload,timeout=aiohttp.ClientTimeout(total=12)) as response:
                if response.status == 200:
                    data = await response.json(content_type=None)
                    if isinstance(data,dict) and data.get('status') is True:
                        answer = data.get('data') or data.get('answer')
                        if isinstance(answer,dict):answer = answer.get('answer') or answer.get('content') or ''
                        if answer and not isinstance(answer,str):answer = str(answer)
                        if answer:
                            step = {'answer':answer}
    except Exception as e:
        print(f'[SPEAKER] خطا در get_answer: {e!r}')
    return step


