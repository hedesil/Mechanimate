extends RefCounted
## The machine of this project: machine/machine.json, written by `forge.py godot` from mecha.json.
## name, path: of the .glb. height: metres to the top of the part `crown`. radius: of the collision. heel: metres from
## the ankle back to the edge of the sole. back, back_name: parts that V hides (every name that begins like this).
## contact: metres that the body walks over a planted foot. tempo: how much faster than the clock it moves. knee: front or back.
## tuning: other values for the exported variables of gear.gd, as for a machine with 6.3 m of contact.

const FILE := "res://machine/machine.json"
const NOTHING := {"name": "none", "path": "", "height": 16.0, "crown": "", "radius": 5.0, "heel": 1.0, "contact": 6.3, "tempo": 1.0, "knee": "front", "back": [], "back_name": "back parts", "tuning": {}}


static func read() -> Dictionary:
	var out := NOTHING.duplicate(true)
	if FileAccess.file_exists(FILE):
		out.merge(JSON.parse_string(FileAccess.get_file_as_string(FILE)), true)
	return out
