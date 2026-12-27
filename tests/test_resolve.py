"""Run the installed Lua menu scripts with the Resolve Lua 5.1 runtime and an in-memory test Media Pool."""
import ctypes as c
import os
from pathlib import Path

folder = Path(os.environ['PROGRAMFILES']) / 'Blackmagic Design' / 'DaVinci Resolve'
scripts = Path(os.environ['APPDATA']) / 'Blackmagic Design' / 'DaVinci Resolve' / 'Support' / 'Fusion' / 'Scripts' / 'Utility'
libpath = os.add_dll_directory(str(folder))
lua = c.CDLL(str(folder / 'lua5.1.dll'))
lua.luaL_newstate.restype = c.c_void_p
lua.lua_tolstring.restype = c.c_char_p
state = c.c_void_p(lua.luaL_newstate())
lua.luaL_openlibs(state)


def run(code):
    if lua.luaL_loadstring(state, code.encode()) or lua.lua_pcall(state, 0, 0, 0):
        raise AssertionError(lua.lua_tolstring(state, -1, None))


try:
    run('os.execute=function(cmd) launched=cmd end')
    run((scripts / 'All in One.lua').read_text('utf-8'))
    run(r'''assert(launched==[[start "" "%LOCALAPPDATA%\AllInOneResolve\All in One.exe"]])''')
    run(r'''
        resolve={}
        function resolve:GetProjectManager() return self end
        function resolve:GetCurrentProject() return self end
        function resolve:GetMediaPool() return self end
        function resolve:ImportMedia(items)
            imported=items[1].FilePath
            return {{name="mock item"}}
        end
        io.open=function(path,mode)
            assert(string.find(path,"latest.txt",1,true))
            return {read=function() return testPath end,close=function() end}
        end
    ''')
    imp = (scripts / 'All in One - Import latest.lua').read_text('utf-8')
    for suffix in ['mp4', 'png', 'wav', 'srt', 'exe']:
        run('imported=nil;testPath=[[D:\\Test folder\\file.'+suffix+']]')
        run(imp)
        run('assert(imported==' + ('nil' if suffix == 'exe' else 'testPath') + ')')
    print('PASS  Launch command, MP4/PNG/WAV/SRT import requests, unsupported file rejection')
finally:
    lua.lua_close(state)
