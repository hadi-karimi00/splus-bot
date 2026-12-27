import jdatetime,os,time

# سرور ممکن است روی UTC باشد؛ ساعت تایمرها و گزارش‌ها باید تهران باشد
if hasattr(time,'tzset'):
    os.environ['TZ'] = 'Asia/Tehran'
    time.tzset()

def get_iran_timestamp():
    return int(jdatetime.datetime.now().timestamp())

def find_owner_file():  
        owner = 'NULL'
        file_chek_owner = 'creator.txt'
        if os.path.isfile(file_chek_owner):
            try:  
                with open(file_chek_owner,"r") as file:  
                    owner = file.read().strip() or 'NULL'
                    return owner
            except Exception as e: 
                owner = 'NULL'  

        return owner

def handle_text_file(filename='spkt.txt', text_input=None):
    import os  
    default_value = 'rude'
    if text_input:
        with open(filename, 'w', encoding='utf-8') as file:  
            file.write(text_input)  
        return
    else: 
        if os.path.exists(filename):
            with open(filename, 'r', encoding='utf-8') as file:  
                content = file.read()  
            return content  
        else: 
            with open(filename, 'w', encoding='utf-8') as file:  
                file.write(default_value)  
            return default_value

async def get_group_info(client, event):
    try:
        input_chat = event.input_chat or await event.get_input_chat()
        if not input_chat:
            return {}
        from splusthon import functions, helpers
        ty = helpers._entity_type(input_chat)
        if ty == helpers._EntityType.CHANNEL:
            full = await client(functions.channels.GetFullChannelRequest(input_chat))
        else:
            full = await client(functions.messages.GetFullChatRequest(input_chat.chat_id))
        full_chat = getattr(full, 'full_chat',None)
        chats = getattr(full,'chats',[])
        chat_obj = chats[0] if chats else None
        title = getattr(chat_obj, 'title',None) or getattr(chat_obj,'first_name', None) or 'نامشخص'
        is_broadcast = getattr(chat_obj,'broadcast', False)
        group_type = 'group' if not is_broadcast else 'channel'
        return {
            'title': title,
            'type': group_type,
            'participants_count': getattr(full_chat, 'participants_count', 0),
            'username': getattr(chat_obj, 'username', None),
            'chat_obj': chat_obj,
            'raw': full,
        }
    except:return False

def writetxt(file_name,info):
    with open(file_name, "w") as file:file.write(info)
