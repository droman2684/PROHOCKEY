-- R5 closed-loop bot (research only). Reads object records from RAM, chases the puck,
-- carries it toward the +Y net (P1 = slots 0-5 attacks +Y), shoots with a C hold time cycling through HOLDS.
-- Records RAM $FFB000-$FFDFFF every frame plus a shot log.
local src = "E:/FrontPageSportsHockeyPro/research/recordings/r2/"
local out = "E:/FrontPageSportsHockeyPro/research/recordings/r6/"
local BASE, STRIDE = 0xFFB04A, 0x80
local HOLDS = {2, 8, 16, 24, 32, 48, 64}
local function X(n) return memory.read_s32_be(BASE + n*STRIDE, "M68K BUS") / 65536 end
local function Y(n) return memory.read_s32_be(BASE + n*STRIDE + 0x14, "M68K BUS") / 65536 end
local function Z(n) return memory.read_s32_be(BASE + n*STRIDE + 0x18, "M68K BUS") / 65536 end
local function dirpad(dx, dy, pad)
  local ang = math.atan(dy, dx); local s = math.floor((ang + math.pi/8) / (math.pi/4)) % 8
  local map = { {"Right"},{"Up","Right"},{"Up"},{"Up","Left"},{"Left"},{"Down","Left"},{"Down"},{"Down","Right"} }
  for _, b in ipairs(map[s+1]) do pad["P1 " .. b] = true end
end
client.speedmode(1600)
savestate.load(src .. "live_after_drop.State")
local f = io.open(out .. "ram_b000.bin", "wb")
local log = io.open(out .. "shots.txt", "w")
log:write("frame carrier hold px py\n")
local holding, holdleft, shotn, cool = false, 0, 0, 0
for fr = 1, 18000 do
  local pad = {}
  local px, py, pz = X(14), Y(14), Z(14)
  local best, bd = -1, 1e9
  for n = 0, 11 do
    local d = math.sqrt((X(n)-px)^2 + (Y(n)-py)^2)
    if d < bd then bd, best = d, n end
  end
  local own = memory.read_u16_be(0xFFBF80, "M68K BUS"); local ours = (own >> 8) == 6 and (own & 0xFF) <= 4; if ours then best = own & 0xFF end
  if holding then
    dirpad(0 - X(best), 268 - Y(best), pad)
    pad["P1 C"] = true
    holdleft = holdleft - 1
    if holdleft <= 0 then holding = false; cool = 40 end
  elseif ours and cool <= 0 then
    if Y(best) > 120 then
      holding = true; shotn = shotn + 1
      holdleft = HOLDS[(shotn - 1) % #HOLDS + 1]
      log:write(fr, " ", best, " ", holdleft, " ", string.format("%.1f %.1f", px, py), "\n")
      dirpad(0 - X(best), 268 - Y(best), pad); pad["P1 C"] = true
    else
      dirpad(0 - X(best), 268 - Y(best), pad)
    end
  else
    -- chase the puck with whoever we control; tap B now and then to switch to the nearest skater
    local me, md = 0, 1e9
    for n = 0, 4 do local d = math.sqrt((X(n)-px)^2 + (Y(n)-py)^2); if d < md then md, me = d, n end end
    dirpad(px - X(me), py - Y(me), pad)
    if fr % 45 == 0 then pad["P1 B"] = true end
  end
  if cool > 0 then cool = cool - 1 end
  if fr % 300 >= 290 and fr % 300 < 292 and pz < -100 then pad = {["P1 C"] = true} end -- nudge through stoppages
  joypad.set(pad); emu.frameadvance()
  local t = memory.read_bytes_as_array(0xFFB000, 0x3000, "M68K BUS")
  local parts = {}
  for k = 1, 0x3000, 4096 do parts[#parts+1] = string.char(table.unpack(t, k, math.min(k + 4095, 0x3000))) end
  f:write(table.concat(parts))
  if fr % 300 == 0 then client.screenshot(string.format("%sshots/r%05d.png", out, fr)) end
end
f:close(); log:close()
client.exit()
