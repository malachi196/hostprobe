#micropython implementation utilies
import re
from hostprobe.exceptions import InvalidIp
import sys
import asyncio
import functools
import time

class _mpipaddress: #micropython implementation of ipaddress.ip_network
    def __init__(self, network:str):
        self.subnet = re.search(r"\d{1,2}$", network).group()
        self.gateway = re.sub(r"/\d{1,2}$", "", network)
        self.netbits = re.sub(r"\.\d{0,3}/\d{1,2}$", "", network)
        if not self.subnet:
            raise InvalidIp(f"'{network}' does not appear to be a valid IPv4 or IPv6 network. If the ip address appears correct, try changing the IP to your router's IP, or the gateway IP, and include subnet prefix bits (eg. \"/24\")")
        self.hostcount = _hostcount(self.subnet)
        self.netstructure = network.split(".")
        self.MODE = self.netstructure[0]
        
    def hosts(self):
        offset = 0
        secoctet = int(self.netstructure[1])
        trioctet = int(self.netstructure[2])
        for i in range(self.hostcount):
            if i == 0:
                continue
            if i % 256  == 0:
                offset += 256
                trioctet += 1
                if trioctet + 1 == 256:
                    trioctet = 0
                    secoctet+= 1
                    if secoctet + 1 == 256:
                        break
            lastoctet=i-offset
            if lastoctet <= 0:
                lastoctet = 1
            if lastoctet == 255:
                continue
            yield f"{self.MODE}.{secoctet}.{trioctet}.{lastoctet}"

def _hostcount(subnetval) -> int:
    outmask = []
    DOTCOUNT = 3
    cdotcount = 0
    for i in range(int(subnetval)):
        outmask.append("1")
        if i < int(subnetval) and cdotcount < 3 and (len(outmask) - cdotcount) % 8 == 0:
            outmask.append(".")
            cdotcount+=1

    while len(outmask) - DOTCOUNT < 32:
        outmask.append("0")
        if cdotcount < 3 and (len(outmask) - cdotcount) % 8 == 0:
            outmask.append(".")
            cdotcount+=1
    outmask = "".join(outmask)
    zcount = 0
    for char in outmask:
        if char == "0":
            zcount += 1
    hostcount = 2**zcount
    return hostcount

def _checkmp():
    if str(sys.implementation.name).lower() == "micropython":
        return True
    else:
        return False

class _FakeThread:
    #alternative to threading for micropython implementation
    def __init__(self, target, args:list = [], kwargs:dict = {}):
        self.target = target
        self.args = args
        self.kwargs = kwargs
        self.aior = None
    
    async def __aiostart(self):
        aiorout = await self.target(*self.args, **self.kwargs)
        self.aior = aiorout
    
    async def __fakethreader(self):
        self.task = asyncio.create_task(self.__aiostart())
        await self.task
    
    def start(self, loop):
        #asyncio.run(self.__fakethreader())
        self.task = loop.create_task(self.target(*self.args, **self.kwargs))

    async def __asyncjoiner(self):
        await self.task
    
    def join(self, loop):
        #asyncio.run(self.__asyncjoiner())
        while not self.task.done():
            loop.run_until_complete(asyncio.sleep(0.01))
            time.sleep(0.001)

def _asyndual(func): 
    #use function as either "def function()" or "async def function()"
    #
    #@_asyndual
    #def example(msg):
    #   print(msg)
    #
    #example("test") #sync version
    #
    #asyncio.run(example.async_version("test")) #async version
    @functools.wraps(func)
    def sync_wrapper(*args, **kwargs):
        return func(*args, **kwargs)
    
    async def async_wrapper(*args, **kwargs):
        return await asyncio.to_thread(func, *args, **kwargs)
    
    sync_wrapper.async_version = async_wrapper
    return sync_wrapper