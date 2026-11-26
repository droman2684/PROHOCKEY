-- NHL94 navigation probe: power on, tap Start every 150 frames, screenshot every 60.
-- Output: research/recordings/nav/  (screens + savestates). Runs on work/nhl94.bin (a copy).
local out = "E:/FrontPageSportsHockeyPro/research/recordings/nav/"
client.speedmode(800)
for fr = 1, 3000 do
  local pad = {}
  if fr % 150 >= 140 and fr % 150 < 146 then pad["P1 Start"] = true end
  joypad.set(pad)
  emu.frameadvance()
  if fr % 60 == 0 then client.screenshot(string.format("%sshots/f%05d.png", out, fr)) end
  if fr % 600 == 0 then savestate.save(string.format("%sf%05d.State", out, fr)) end
end
client.exit()
