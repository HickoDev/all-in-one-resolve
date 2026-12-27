-- AllInOneResolve | import only the most recent completed export, on request.
local root = os.getenv("LOCALAPPDATA")
if not root then return end
local file = io.open(root .. [[\AllInOneResolve\latest.txt]], "rb")
if not file then
    print("All in One: export a video or cutout first.")
    return
end
local path = file:read("*l")
file:close()
local formats = {mp4=true, png=true, wav=true, srt=true}
if not path or not formats[path:lower():match("%.(%w+)$")] then
    print("All in One: no valid export to import.")
    return
end
local editor = resolve or (bmd and bmd.scriptapp("Resolve"))
local manager = editor and editor:GetProjectManager()
local project = manager and manager:GetCurrentProject()
local pool = project and project:GetMediaPool()
if not pool then
    print("All in One: open a Resolve project and choose a bin first.")
    return
end
local ok, clips = pcall(function() return pool:ImportMedia({{FilePath=path}}) end)
if not ok or not clips or not next(clips) then
    print("All in One: could not import this file. Drag the saved result into your Media Pool.")
else
    print("All in One: imported " .. path)
end
