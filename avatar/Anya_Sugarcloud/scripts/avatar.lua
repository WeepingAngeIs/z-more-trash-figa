-- Sugarcloud: a small, friendly controller for Anya's editable Figura avatar.
-- Model/animation base and the bundled libraries retain their original credits.
-- This is the only entry script. Do not also load the older Jackalope scripts.

require("lib.GSAnimBlend")
local handleAnimations = require("lib.JimmyAnims")
local squapi = require("lib.SquAPI")
local swinging = require("lib.swinging_physics")

local char = models.models.model.whole
local head = char.body.head.hed
local face = head.cute_face
local anim = animations["models.model"]
local fp = models.models.things

-- Check the required replacement face before hiding the vanilla player.
assert(face and face.open_eyes and face.closed_eyes,
    "Sugarcloud's cute_face groups are missing from models/model.bbmodel")
local faces = {face}
for _, name in ipairs({"Portrait", "Skull"}) do
    local copy = fp[name] and fp[name].cute_face
    if copy then faces[#faces + 1] = copy end
end

handleAnimations(anim)

-- Keep the supplied base's normal movement, held items and smooth head tracking.
local headMotion = squapi.smoothHead:new({char.body, char.body.head}, nil, 0.04, nil, true)
squapi.leg:new(char.Rightleg, 0.7, true, nil)
squapi.leg:new(char.Leftleg, 0.7, false, nil)

local ears = squapi.ear:new(head.ears.r_ear, head.ears.l_ear,
    0.55, true, 1.2, false, 3000, nil, nil)

local hair = head.hair
swinging.swingOnHead(hair.front_hair, 90, {-2, 5, 0, 0, -4, 4})
swinging.swingOnHead(hair.front_hair.f_right_h, 90, {-5, 7, 0, 0, -4, 4})
swinging.swingOnHead(hair.front_hair.f_right_h.f_right_h2, 90,
    {-10, 15, 0, 0, -4, 6}, hair.front_hair.f_right_h, 1)
swinging.swingOnHead(hair.front_hair.f_right_h.f_right_h2.f_right_h3, 90,
    {-10, 15, 0, 0, -4, 6}, hair.front_hair.f_right_h.f_right_h2, 2)
swinging.swingOnHead(hair.front_hair.f_left_h, 90, {-5, 7, 0, 0, -4, 4})
swinging.swingOnHead(hair.front_hair.f_left_h.f_left_h2, 90,
    {-10, 15, 0, 0, -6, 4}, hair.front_hair.f_left_h, 1)
swinging.swingOnHead(hair.front_hair.f_left_h.f_left_h2.f_left_h3, 90,
    {-10, 15, 0, 0, -6, 4}, hair.front_hair.f_left_h.f_left_h2, 2)
swinging.swingOnHead(hair.left_hair, 90, {-5, 7, 0, 0, -4, 4})
swinging.swingOnHead(hair.right_hair, 90, {-5, 7, 0, 0, -4, 4})
swinging.swingOnHead(hair.bow_ribbon, 90, {-7, 2, 0, 0, -4, 4})
swinging.swingOnHead(hair.bow_ribbon.braid, 90,
    {-30, 5, 0, 0, -4, 4}, hair.bow_ribbon, 1)
swinging.swingOnHead(hair.bow_ribbon.braid.braid1.b1.b2.b3, 90,
    {-30, 5, 0, 0, -4, 4}, hair.bow_ribbon.braid, 2)
swinging.swingOnBody(char.body.Body.skirt, 90, {-4, 4, 0, 0, -4, 4})

char.body.LeftArm.LeftItemPivot:setScale(0.8, 0.8, 0.8)
char.body.RightArm.RightItemPivot:setScale(0.8, 0.8, 0.8)

anim.i1:setSpeed(0.18)
anim.i2:setSpeed(0.40)
anim.i3:setSpeed(0.24)
anim.sleepy:setSpeed(0.15):setPriority(15):setBlendTime(4)
anim.sitanim:setPriority(10):setBlendTime(4)
anim.blink:stop()
anim.idle2:stop()

local sit, sleepy, happy = false, false, false
local wings, idleMotion = true, true
local blinkLeft = 0
local blinkWait = 80
local sleepingInBed = false
local syncTicks = 0
local actions = {}

local function updateFace()
    local closed = sleepy or happy or sleepingInBed or blinkLeft > 0
    for _, current in ipairs(faces) do
        current.open_eyes:setVisible(not closed)
        current.closed_eyes:setVisible(closed)
    end
end

local function refreshActions()
    if not host:isHost() then return end
    if actions.sit then actions.sit:setToggled(sit) end
    if actions.sleepy then actions.sleepy:setToggled(sleepy) end
    if actions.happy then actions.happy:setToggled(happy) end
    if actions.wings then actions.wings:setToggled(wings) end
    if actions.motion then actions.motion:setToggled(idleMotion) end
end

local function applyState()
    anim.sitanim:setPlaying(sit)
    anim.sleepy:setPlaying(sleepy)
    anim.i1:setPlaying(idleMotion)
    anim.i2:setPlaying(idleMotion and wings)
    anim.i3:setPlaying(idleMotion and not sleepy)
    char.body.Body.wings:setVisible(wings)
    updateFace()
    refreshActions()
end

-- One small state ping also lets newly arriving viewers catch the current look.
function pings.sugarcloudState(newSit, newSleepy, newHappy, newWings, newMotion)
    sit = newSit == true
    sleepy = newSleepy == true
    happy = newHappy == true
    wings = newWings == true
    idleMotion = newMotion == true
    applyState()
end

local function sendState(newSit, newSleepy, newHappy, newWings, newMotion)
    pings.sugarcloudState(newSit, newSleepy, newHappy, newWings, newMotion)
end

-- The older narrow face and antlers stay hidden; no texture recoloring runs.
for _, name in ipairs({"eyes", "horns", "headwings"}) do
    if head[name] then head[name]:setVisible(false) end
end
fp.LeftArm:setVisible(false)
fp.RightArm:setVisible(false)

if host:isHost() then
    local page = action_wheel:newPage()
    action_wheel:setPage(page)
    local function toggle(title, item, initial, callback)
        return page:newAction():title(title):item(item)
            :hoverColor(0.96, 0.71, 0.85)
            :toggleColor(0.71, 0.84, 0.97)
            :toggled(initial):onToggle(callback)
    end
    actions.sit = toggle("Sit", "minecraft:pink_carpet", false,
        function(value) sendState(value, sleepy, happy, wings, idleMotion) end)
    actions.sleepy = toggle("Sleepy", "minecraft:pink_bed", false,
        function(value) sendState(sit, value, happy, wings, idleMotion) end)
    actions.happy = toggle("Happy eyes", "minecraft:cookie", false,
        function(value) sendState(sit, sleepy, value, wings, idleMotion) end)
    actions.wings = toggle("Little wings", "minecraft:feather", true,
        function(value) sendState(sit, sleepy, happy, value, idleMotion) end)
    actions.motion = toggle("Idle motion", "minecraft:pink_tulip", true,
        function(value) sendState(sit, sleepy, happy, wings, value) end)
    page:newAction():title("Reset to default"):item("minecraft:milk_bucket")
        :hoverColor(0.96, 0.71, 0.85)
        :onLeftClick(function() sendState(false, false, false, true, true) end)
end

events.TICK:register(function()
    sleepingInBed = player:getPose() == "SLEEPING"
    if blinkLeft > 0 then
        blinkLeft = blinkLeft - 1
    elseif not (sleepy or happy or sleepingInBed) then
        blinkWait = blinkWait - 1
        if blinkWait <= 0 then
            blinkLeft = 2
            blinkWait = math.random(60, 110)
        end
    end
    updateFace()

    -- Walking or changing pose ends a cosmetic sit, so it cannot snag locomotion.
    local velocity = player:getVelocity()
    local moving = velocity.x * velocity.x + velocity.z * velocity.z > 0.0016
    if sit and (moving or player:getPose() ~= "STANDING" or not player:isOnGround()) then
        sit, sleepy = false, false
        applyState()
        if host:isHost() then sendState(sit, sleepy, happy, wings, idleMotion) end
    end

    if host:isHost() then
        syncTicks = syncTicks + 1
        if syncTicks >= 100 then
            syncTicks = 0
            sendState(sit, sleepy, happy, wings, idleMotion)
        end
    end
end, "sugarcloud_tick")

events.RENDER:register(function(_, context)
    local firstPerson = context == "FIRST_PERSON"
    char.body.LeftArm:setVisible(not firstPerson)
    char.body.RightArm:setVisible(not firstPerson)
    fp.LeftArm:setVisible(firstPerson)
    fp.RightArm:setVisible(firstPerson)
end, "sugarcloud_first_person")

applyState()
vanilla_model.PLAYER:setVisible(false)
vanilla_model.ARMOR:setVisible(false)
vanilla_model.ELYTRA:setVisible(false)
