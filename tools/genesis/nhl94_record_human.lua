-- Human-play recorder (research only). YOU play; this records RAM + your pad every frame.
-- Use it to generate shot / goalie / check / pass data that the bot can't produce reliably.
--
-- How to run (from E:\FrontPageSportsHockeyPro\GenesisAnalysis\BizHawk-2.11.1):
--   EmuHawk.exe --lua="E:/FrontPageSportsHockeyPro/tools/genesis/nhl94_record_human.lua" "E:/FrontPageSportsHockeyPro/work/nhl94.bin"
-- It loads the post-faceoff savestate, then records until you close BizHawk or MAXF frames pass.
-- Suggested session (~5 min): take lots of shots (tap C = wrist, hold C = slap), pass with B,
-- body-check with C on defense, skate into the boards, and let the CPU shoot on you.
-- Output: research/recordings/human_<time>/ram_b000.bin (12 KB/frame) + pad.txt
local src = "E:/FrontPageSportsHockeyPro/research/recordings/r2/live_after_drop.State"
local dir = "E:/FrontPageSportsHockeyPro/research/recordings/human_" .. os.date("%Y%m%d_%H%M%S") .. "/"
os.execute('mkdir "' .. dir:gsub("/", "\\") .. '"')
local MAXF = 60 * 60 * 10
savestate.load(src)
client.speedmode(100)
local f = io.open(dir .. "ram_b000.bin", "wb")
local pad = io.open(dir .. "pad.txt", "w")
pad:write("frame buttons\n")
for fr = 1, MAXF do
  emu.frameadvance()
  local j = joypad.get(1)
  local k = {}
  for name, v in pairs(j) do if v == true then k[#k+1] = name end end
  table.sort(k)
  pad:write(fr, " ", table.concat(k, ","), "\n")
  local t = memory.read_bytes_as_array(0xFFB000, 0x3000, "M68K BUS")
  local parts = {}
  for i = 1, 0x3000, 4096 do parts[#parts+1] = string.char(table.unpack(t, i, math.min(i + 4095, 0x3000))) end
  f:write(table.concat(parts))
  if fr % 600 == 0 then f:flush(); pad:flush() end
end
f:close(); pad:close()
