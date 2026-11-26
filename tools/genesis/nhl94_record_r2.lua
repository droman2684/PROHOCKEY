-- R2: from r1/faceoff.State. Wait for the drop, then cardinal stick holds with release gaps.
-- Purpose: identify the controlled skater, measure accel / top speed / glide / turning.
local src = "E:/FrontPageSportsHockeyPro/research/recordings/r1/"
local out = "E:/FrontPageSportsHockeyPro/research/recordings/r2/"
client.speedmode(800)
savestate.load(src .. "faceoff.State")
local seq = { {320,{}}, {90,{"Up"}}, {90,{}}, {90,{"Right"}}, {90,{}}, {90,{"Left"}}, {90,{}},
              {90,{"Down"}}, {60,{}}, {60,{"Up","A"}}, {60,{}} , {90,{"Up"}}, {30,{"Down"}}, {60,{}} }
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
    if fr == 330 then savestate.save(out .. "live_after_drop.State") end
  end
end
f:close(); inp:close()
client.exit()
