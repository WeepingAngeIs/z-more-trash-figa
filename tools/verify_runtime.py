"""Run focused Lua controller tests with strict model paths and mocked Figura APIs.

This checks our state/visibility logic, not Minecraft rendering or bundled libraries.
Needs the host's liblua5.4; does not install anything or run the avatar in Minecraft.
"""
from pathlib import Path
import argparse
import ctypes
import ctypes.util
import json

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--avatar-root", type=Path,
                    help="Test the finished avatar's exact model hierarchy and controller")
args = parser.parse_args()
BASE = args.avatar_root.resolve() if args.avatar_root else HERE.parent / "avatar" / "Anya_Sugarcloud"
CONTROLLER = BASE / "scripts/avatar.lua"


def group_tree(model):
    groups = {g["uuid"]: g for g in model.get("groups", [])}

    def visit(nodes):
        out = {}
        for node in nodes:
            if isinstance(node, dict):
                group = {**groups.get(node.get("uuid"), {}), **node}
                out[group["name"]] = visit(node.get("children", []))
        return out

    return visit(model["outliner"])


def lua_parts(tree):
    return "{" + ",".join(
        f"[{json.dumps(name)}]=part({json.dumps(name)},{lua_parts(children)})"
        for name, children in tree.items()
    ) + "}"


model = json.loads((BASE / "models/model.bbmodel").read_text())
things = json.loads((BASE / "models/things.bbmodel").read_text())
tree = group_tree(model)
things_tree = group_tree(things)

PRELUDE = r'''
local hostFlag = HOST_FLAG
local Part = {}
function part(name, children)
    children.name = name
    children.visible = true
    return setmetatable(children, {__index=Part})
end
function Part:setVisible(value) self.visible=value; return self end
function Part:setScale(...) self.scale={...}; return self end
function Part:getVisible() return self.visible end
local Animation = {}
function animation() return setmetatable({playing=false}, {__index=Animation}) end
function Animation:setSpeed(v) self.speed=v; return self end
function Animation:setPriority(v) self.priority=v; return self end
function Animation:setBlendTime(v) self.blend=v; return self end
function Animation:setPlaying(v) self.playing=v; return self end
function Animation:stop() self.playing=false; return self end
local eventMethods = {}
function eventMethods:register(fn, name) self.handlers[name]=fn end
function event() return setmetatable({handlers={}}, {__index=eventMethods}) end
events = {TICK=event(), RENDER=event()}
host = {isHost=function() return hostFlag end}
vanilla_model={PLAYER=part('PLAYER',{}),ARMOR=part('ARMOR',{}),ELYTRA=part('ELYTRA',{})}
player={pose='STANDING', velocity={x=0,y=0,z=0}, ground=true}
function player:getPose() return self.pose end
function player:getVelocity() return self.velocity end
function player:isOnGround() return self.ground end
pings = {}
local wheel={actions={}}
function wheel:newAction()
    local action={}
    for _, key in ipairs({'title','item','hoverColor','toggleColor','toggled'}) do
        action[key]=function(self,value) self['_'..key]=value; return self end
    end
    function action:setToggled(v) self._toggled=v; return self end
    function action:onToggle(fn) self.toggleHandler=fn; return self end
    function action:onLeftClick(fn) self.clickHandler=fn; return self end
    self.actions[#self.actions+1]=action
    return action
end
action_wheel={newPage=function() return wheel end,setPage=function() end}
package.preload['lib.GSAnimBlend']=function() return {} end
package.preload['lib.JimmyAnims']=function()
    return function(a) assert(a==animations['models.model']) end
end
package.preload['lib.SquAPI']=function()
    local function setup(_,p)
        assert(p, 'Missing model part passed to SquAPI')
        return {enabled=true}
    end
    return {smoothHead={new=setup},leg={new=setup},ear={new=setup}}
end
package.preload['lib.swinging_physics']=function()
    local function setup(p) assert(p,'Missing model part passed to swinging_physics') end
    return {swingOnHead=setup,swingOnBody=setup}
end
'''

CHECKS = r'''
local char=models.models.model.whole
local head=char.body.head.hed
local face=head.cute_face
local fp=models.models.things
local anim=animations['models.model']
local tick=events.TICK.handlers.sugarcloud_tick
local render=events.RENDER.handlers.sugarcloud_first_person
assert(tick and render,'Named callbacks registered')
assert(face.open_eyes.visible and not face.closed_eyes.visible,'Default friendly open eyes')
for _, name in ipairs({'eyes','horns','headwings'}) do
    assert(not head[name] or not head[name].visible,'Old face/antlers hidden or removed')
end
assert(fp.Portrait.visible and fp.Skull.visible,'New portrait and skull remain available')
assert(fp.Portrait.cute_face.open_eyes.visible and not fp.Skull.cute_face.closed_eyes.visible,'Portrait/skull face initialized')
assert(not fp.LeftArm.visible and not fp.RightArm.visible,'FP arms hidden outside first person')
assert(not vanilla_model.PLAYER.visible,'Vanilla body hidden after successful setup')
local pingCount=0
local state=pings.sugarcloudState
pings.sugarcloudState=function(...) pingCount=pingCount+1; state(...) end
for i=1,79 do tick() end
assert(face.open_eyes.visible,'Blink waits 80 ticks initially')
tick()
assert(face.closed_eyes.visible and not face.open_eyes.visible,'Blink closes on tick 80')
assert(fp.Portrait.cute_face.closed_eyes.visible and fp.Skull.cute_face.closed_eyes.visible,'Portrait/skull blink together')
tick()
assert(face.closed_eyes.visible,'Blink holds for the second tick')
tick()
assert(face.open_eyes.visible and not face.closed_eyes.visible,'Blink reopens')
render(0,'FIRST_PERSON')
assert(not char.body.LeftArm.visible and not char.body.RightArm.visible,'Main arms hide in FP')
assert(fp.LeftArm.visible and fp.RightArm.visible,'FP arms show in FP')
render(0,'RENDER')
assert(char.body.LeftArm.visible and char.body.RightArm.visible,'Main arms restore after FP')
assert(not fp.LeftArm.visible and not fp.RightArm.visible,'FP arms hide after FP')
if hostFlag then
    assert(#wheel.actions==6,'Six uncluttered wheel actions')
    wheel.actions[3].toggleHandler(true)
    assert(face.closed_eyes.visible,'Happy eyes close')
    wheel.actions[3].toggleHandler(false)
    assert(face.open_eyes.visible,'Happy eyes reopen')
    wheel.actions[2].toggleHandler(true)
    assert(face.closed_eyes.visible and anim.sleepy.playing,'Sleepy face and pose')
    wheel.actions[2].toggleHandler(false)
    assert(face.open_eyes.visible and not anim.sleepy.playing,'Sleepy restores')
    wheel.actions[4].toggleHandler(false)
    assert(not char.body.Body.wings.visible and not anim.i2.playing,'Wings hide and idle stops')
    wheel.actions[5].toggleHandler(false)
    assert(not anim.i1.playing and not anim.i2.playing and not anim.i3.playing,'Idle motion disables')
    wheel.actions[1].toggleHandler(true)
    tick()
    assert(anim.sitanim.playing,'Sit persists while standing still')
    player.velocity.x=0.1
    tick()
    assert(not anim.sitanim.playing and wheel.actions[1]._toggled==false,'Movement exits sit')
    player.velocity.x=0
    wheel.actions[6].clickHandler()
    assert(face.open_eyes.visible and char.body.Body.wings.visible,'Reset restores appearance')
    assert(anim.i1.playing and anim.i2.playing and anim.i3.playing,'Reset restores idle')
    local before=pingCount
    for i=1,100 do tick() end
    assert(pingCount==before+1,'Exactly one periodic state ping per 100 ticks')
else
    assert(#wheel.actions==0,'Viewers do not create a wheel')
    for i=1,100 do tick() end
    assert(pingCount==0,'Viewer never sends periodic pings')
    state(false,false,true,false,false)
    assert(face.closed_eyes.visible and not char.body.Body.wings.visible,'Viewer receives state')
    state(false,false,false,true,true)
end
player.pose='SLEEPING'; tick()
assert(face.closed_eyes.visible,'Native sleeping closes eyes')
player.pose='STANDING'; tick()
assert(face.open_eyes.visible,'Waking restores eyes')
print('PASS '..(hostFlag and 'host' or 'viewer')..' controller state, blink, actions and visibility')
'''

lib = ctypes.CDLL(ctypes.util.find_library("lua5.4"))
lib.luaL_newstate.restype = ctypes.c_void_p
lib.luaL_openlibs.argtypes = [ctypes.c_void_p]
lib.luaL_loadstring.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
lib.luaL_loadstring.restype = ctypes.c_int
lib.lua_pcallk.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                         ctypes.c_longlong, ctypes.c_void_p]
lib.lua_pcallk.restype = ctypes.c_int
lib.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
lib.lua_tolstring.restype = ctypes.c_char_p
lib.lua_close.argtypes = [ctypes.c_void_p]

for host_flag in (True, False):
    script = PRELUDE.replace("HOST_FLAG", "true" if host_flag else "false")
    script += "\nmodels={models={model=part('model'," + lua_parts(tree) + "),"
    script += "things=part('things'," + lua_parts(things_tree) + ")}}\n"
    script += "animations={['models.model']={" + ",".join(
        f"[{json.dumps(a['name'])}]=animation()" for a in model["animations"]
    ) + "}}\n"
    script += CONTROLLER.read_text() + "\n" + CHECKS
    state = lib.luaL_newstate()
    lib.luaL_openlibs(state)
    code = lib.luaL_loadstring(state, script.encode())
    if code == 0:
        code = lib.lua_pcallk(state, 0, -1, 0, 0, None)
    if code:
        error = lib.lua_tolstring(state, -1, None).decode()
        lib.lua_close(state)
        raise RuntimeError(error)
    lib.lua_close(state)
print('Scope: Lua state/visibility logic only; Figura APIs and bundled controllers mocked.')
