-- Lockstep bridge: MAME runs only when the referee says so. Commands arrive on stdin, one per line;
-- replies go to stdout prefixed "@@ ". Blocking on stdin inside frame_done pauses the emulated machine.
-- ram FILE: the 128 KB of work RAM (TMS34010 addresses are BIT addresses: byte k of the file is at 0x1000000 + 8*k)
-- run N b1 b2 x1 y1 x2 y2 : hold digital bits (1 trigger, 2 bomb, 4 coin, 8 start) and gun positions (0-255) for N frames
local m = manager.machine
local fields = {}
for _, p in pairs(m.ioport.ports) do for name, f in pairs(p.fields) do fields[name] = f end end
local function apply(player, mask, x, y)
  fields["P" .. player .. " Trigger"]:set_value((mask & 1) ~= 0 and 1 or 0)
  fields["P" .. player .. " Bomb"]:set_value((mask & 2) ~= 0 and 1 or 0)
  fields["Coin " .. player]:set_value((mask & 4) ~= 0 and 1 or 0)
  fields[(player == 1 and "1 Player Start" or "2 Players Start")]:set_value((mask & 8) ~= 0 and 1 or 0)
  local sx, sy = (player == 1 and "AD Stick X" or "AD Stick X 2"), (player == 1 and "AD Stick Y" or "AD Stick Y 2")
  fields[sx]:set_value(x); fields[sy]:set_value(y)
end
local space = m.devices[":maincpu"].spaces["program"]
local remaining = 0
local function reply(s) io.stdout:write("@@ " .. s .. "\n"); io.stdout:flush() end
local function words(line) local t = {} for w in line:gmatch("%S+") do t[#t+1] = w end return t end
local function command_loop()
  while true do
    local line = io.stdin:read("l")
    if line == nil then m:exit(); return end
    local w = words(line)
    local cmd = w[1]
    if cmd == "run" then
      remaining = tonumber(w[2])
      apply(1, tonumber(w[3]), tonumber(w[5]), tonumber(w[6]))
      apply(2, tonumber(w[4]), tonumber(w[7]), tonumber(w[8]))
      return
    elseif cmd == "frame" then
      local scr = m.screens[":screen"]
      local px, wd, h = scr:pixels()
      local fh = io.open(w[2], "wb"); fh:write(px); fh:close()
      reply("frame " .. wd .. " " .. h)
    elseif cmd == "ram" then
      local fh = io.open(w[2], "wb"); fh:write(space:read_range(0x1000000, 0x10fffff, 8, 8)); fh:close()
      reply("ram")
    elseif cmd == "save" then m:save(w[2]); reply("save")
    elseif cmd == "load" then m:load(w[2]); remaining = 0; reply("load")
    elseif cmd == "quit" then m:exit(); return
    else reply("error unknown " .. tostring(cmd)) end
  end
end
emu.register_frame_done(function()
  if remaining > 0 then remaining = remaining - 1 end
  if remaining == 0 then reply("ready " .. tostring(m.screens[":screen"]:frame_number())); command_loop() end
end)
