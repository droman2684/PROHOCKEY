-- R4: P1 idle for 7200 frames from r2/live_after_drop.State so the CPU attacks: shots, saves, goals, whistles, faceoffs.
-- Stores RAM $FFB000-$FFDFFF (12 KB/frame) to keep the file small.
local src = "E:/FrontPageSportsHockeyPro/research/recordings/r2/"
local out = "E:/FrontPageSportsHockeyPro/research/recordings/r4/"
client.speedmode(800)
savestate.load(src .. "live_after_drop.State")
local f = io.open(out .. "ram_b000.bin", "wb")
for fr = 1, 7200 do
  joypad.set({}); emu.frameadvance()
  local t = memory.read_bytes_as_array(0xFFB000, 0x3000, "M68K BUS")
  local parts = {}
  for k = 1, 0x3000, 4096 do parts[#parts+1] = string.char(table.unpack(t, k, math.min(k + 4095, 0x3000))) end
  f:write(table.concat(parts))
  if fr % 60 == 0 then client.screenshot(string.format("%sshots/r%05d.png", out, fr)) end
end
f:close()
client.exit()
