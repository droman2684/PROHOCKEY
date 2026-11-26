-- R1 recording: boot -> Start pulses (menus only to reach play) -> opening faceoff savestate
-- -> 900 frames of full work-RAM dumps while driving P1's stick in a known pattern.
-- Output research/recordings/r1/: faceoff.State, ram.bin (64 KB/frame), inputs.txt, shots/.
local out = "E:/FrontPageSportsHockeyPro/research/recordings/r1/"
client.speedmode(800)
for fr = 1, 950 do
  local pad = {}
  if fr % 150 >= 140 and fr % 150 < 146 then pad["P1 Start"] = true end
  joypad.set(pad); emu.frameadvance()
end
savestate.save(out .. "faceoff.State")
-- pattern: idle 60 | Up 120 | none 90 (glide) | Right 90 | none 60 | Down 90 | Left 60 + A(burst) | none 90 | Up+Right 120 | none 120
local seq = { {60,{}}, {120,{"Up"}}, {90,{}}, {90,{"Right"}}, {60,{}}, {90,{"Down"}},
              {60,{"Left","A"}}, {90,{}}, {120,{"Up","Right"}}, {120,{}} }
local f = io.open(out .. "ram.bin", "wb")
local inp = io.open(out .. "inputs.txt", "w")
local fr = 0
for _, s in ipairs(seq) do
  for i = 1, s[1] do
    fr = fr + 1
    local pad = {}
    for _, b in ipairs(s[2]) do pad["P1 " .. b] = true end
    joypad.set(pad); emu.frameadvance()
    local t = memory.read_bytes_as_array(0xFF0000, 0x10000, "M68K BUS")
    local parts = {}
    for k = 1, 0x10000, 4096 do parts[#parts+1] = string.char(table.unpack(t, k, k + 4095)) end
    f:write(table.concat(parts))
    inp:write(fr, " ", table.concat(s[2], ","), "\n")
    if fr % 30 == 0 then client.screenshot(string.format("%sshots/r%04d.png", out, fr)) end
  end
end
f:close(); inp:close()
client.exit()
