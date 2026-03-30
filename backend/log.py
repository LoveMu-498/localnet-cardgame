class Log():
    INFO = '[INFO] 系统消息：'
    SUCCESS = '[SUCCESS] '
    ERROR = '[ERROR] '
    BROADCAST = '[BROADCAST] 系统广播： '

    @staticmethod
    def log(msg_type, msg, target=None, route=None, function=None):
        result_msg = msg_type + msg
        if target:
            result_msg += f'[CLIENT] 客户端sid：{target} '
        if route:
            result_msg += f'[ROUTE] 路由地址: "{route}"'
        if function:
            result_msg += f'[FUNCTION] 处理器： "{function}"'
        print(result_msg, flush=True)

    @staticmethod
    def send(msg, target, route):
        print(f'[SEND] 服务器在路由地址："{route}" 上确认发送信息给客户端sid:{target}')

    @staticmethod
    def receive(source, route, data=None):
        msg = f'[RECEIVE] 服务器收到客户端sid：{source} 发送来的路由："{route}" 请求'
        if data:
            msg = msg + f', 附带数据内容为:{data}'
        print(msg, flush=True)