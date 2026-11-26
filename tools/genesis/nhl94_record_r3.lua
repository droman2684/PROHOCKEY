-- R3: puck events. From r2/live_after_drop.State, 1800 frames.
-- Stick cycles Up/UpRight/Right/DownRight/... every 45 frames; buttons on a schedule:
--   C tap at fr%120==60, C hold 30f at fr%360==200, B tap at fr%120==20, A tap at fr%240==100.
local src = "E:/FrontPageSportsHockeyPro/research/recordings/r2/"
local out = "E:/FrontPageSportsHockeyPro/research/recordings/r3/"
client.speedmode(800)
savestate.load(src .. "live_after_drop.State")
local dirs = { {"Up"},{"Up","Right"},{"Right"},{"Down","Right"},{"Down"},{"Down","Left"},{"Left"},{"Up","Left"} }
local f = io.open(out .. "ram.bin", "wb")
local inp = io.open(out .. "inputs.txt", "w")
for fr = 1, 1800 do
  local pad = {}
  for _, b in ipairs(dirs[(math.floor(fr / 45) % 8) + 1]) do pad["P1 " .. b] = true end
  if fr % 120 >= 60 and fr % 120 < 63 then pad["P1 C"] = true end
  if fr % 360 >= 200 and fr % 360 < 230 then pad["P1 C"] = true end
  if fr % 120 >= 20 and fr % 120 < 23 then pad["P1 B"] = true end
  if fr % 240 >= 100 and fr % 240 < 103 then pad["P1 A"] = true end
  joypad.set(pad); emu.frameadvance()
  local t = memory.read_bytes_as_array(0xFF0000, 0x10000, "M68K BUS")
  local parts = {}
  for k = 1, 0x10000, 4096 do parts[#parts+1] = string.char(table.unpack(t, k, k + 4095)) end
  f:write(table.concat(parts))
  local k = {} for n, v in pairs(pad) do k[#k+1] = (n:gsub("P1 ", "")) end
  table.sort(k); inp:write(fr, " ", table.concat(k, ","), "\n")
  if fr % 30 == 0 then client.screenshot(string.format("%sshots/r%04d.png", out, fr)) end
end
f:close(); inp:close()
client.exit()
