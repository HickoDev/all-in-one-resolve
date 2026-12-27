-- AllInOneResolve | launch the native companion without blocking Resolve.
local root = os.getenv("LOCALAPPDATA")
if not root then return end
local app = root .. [[\AllInOneResolve\All in One.exe]]
local file = io.open(app, "rb")
if not file then
    print("All in One is missing. Run Install.cmd from the kit.")
    return
end
file:close()
os.execute([[start "" "%LOCALAPPDATA%\AllInOneResolve\All in One.exe"]])
