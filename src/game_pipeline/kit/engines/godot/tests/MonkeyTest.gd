extends Node
## Joueur imprévisible : clique et appuie au hasard dans la scène principale. Échoue si plus rien ne bouge.
## Lancé par : python tools/pipeline/guard.py --tests, qui met les sauvegardes à l'abri.
## Options après « -- » : --seed=1 --steps=3000

## Textes des boutons à ne jamais toucher : ils quittent le jeu ou ouvrent un site.
const FORBIDDEN: Array[String] = ["Quitter", "Quit", "Exit", "Ouvrir", "Open"]
## Actions sans aucun changement à l'écran avant de déclarer un blocage.
const PATIENCE := 400

var _rng := RandomNumberGenerator.new()
var _game: Node
var _actions: Array[StringName] = []


func _ready() -> void:
	if OS.get_environment("PIPELINE_ISOLATED") != "1":
		print("Refusé : ce test joue pour de vrai et pourrait écraser une sauvegarde. Passer par guard.py --tests.")
		get_tree().quit(2)
		return
	var steps := 3000
	var number := 1
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--seed="):
			number = int(arg.get_slice("=", 1))
		if arg.begins_with("--steps="):
			steps = int(arg.get_slice("=", 1))
	_rng.seed = number
	seed(number)
	for action in InputMap.get_actions():
		if not str(action).begins_with("ui_") or action in [&"ui_accept", &"ui_cancel", &"ui_left", &"ui_right", &"ui_up", &"ui_down"]:
			_actions.append(action)
	var path: String = ProjectSettings.get_setting("application/run/main_scene", "")
	if path.is_empty():
		print("Singe %d : pas de scène principale" % number)
		get_tree().quit(1)
		return
	process_mode = Node.PROCESS_MODE_ALWAYS
	_start(path)
	var problem: String = await _play(steps)
	print("Singe %d : %s" % [number, "OK" if problem.is_empty() else "BLOQUÉ, " + problem])
	get_tree().quit(0 if problem.is_empty() else 1)


## La scène principale devient la scène courante, comme en jeu : elle peut en changer sans arrêter le test.
func _start(path: String) -> void:
	_game = (load(path) as PackedScene).instantiate()
	(func() -> void:
		get_tree().root.add_child(_game)
		get_tree().current_scene = _game).call_deferred()


func _play(steps: int) -> String:
	await get_tree().process_frame
	await get_tree().process_frame
	var last := 0
	var idle := 0
	for step in steps:
		_act()
		await get_tree().process_frame
		var now := _state()
		idle = idle + 1 if now == last else 0
		last = now
		if idle > PATIENCE:
			return "rien n'a changé pendant %d actions (étape %d)" % [PATIENCE, step]
	return ""


## Ce que le joueur voit : textes et positions, sans le focus, qui bouge même dans un jeu bloqué.
## À compléter avec l'état de la partie pour une détection plus fine.
func _state() -> int:
	var seen: Array = []
	for node in _visible_nodes(get_tree().root):
		seen.append(node.get_instance_id())
		if node is Control:
			seen.append(node.get("text"))
			seen.append((node as Control).global_position)
		elif node is Node2D:
			seen.append((node as Node2D).global_transform)
		elif node is Node3D:
			seen.append((node as Node3D).global_transform)
	return hash(seen)


func _visible_nodes(from: Node) -> Array[Node]:
	var found: Array[Node] = []
	for child in from.get_children():
		if child == self or (child is CanvasItem and not (child as CanvasItem).visible) or (child is Node3D and not (child as Node3D).visible):
			continue
		found.append(child)
		found.append_array(_visible_nodes(child))
	return found


func _act() -> void:
	var buttons := _visible_nodes(get_tree().root).filter(func(node: Node) -> bool:
		return node is BaseButton and not (node as BaseButton).disabled and not _is_forbidden(node))
	if not buttons.is_empty() and _rng.randf() < 0.6:
		_click((buttons[_rng.randi() % buttons.size()] as Control).get_global_rect())
	elif not _actions.is_empty() and _rng.randf() < 0.8:
		_press(_actions[_rng.randi() % _actions.size()])
	else:
		_click(get_viewport().get_visible_rect())


func _is_forbidden(node: Node) -> bool:
	return node != null and str(node.get("text")).strip_edges() in FORBIDDEN


func _press(action: StringName) -> void:
	if action == &"ui_accept" and _is_forbidden(get_viewport().gui_get_focus_owner()):
		return
	for pressed: bool in [true, false]:
		var event := InputEventAction.new()
		event.action = action
		event.pressed = pressed
		Input.parse_input_event(event)


func _click(area: Rect2) -> void:
	var at := area.position + area.size * Vector2(_rng.randf_range(0.2, 0.8), _rng.randf_range(0.2, 0.8))
	for node in _visible_nodes(get_tree().root):
		if node is BaseButton and _is_forbidden(node) and (node as Control).get_global_rect().has_point(at):
			return
	var motion := InputEventMouseMotion.new()
	motion.position = at
	motion.global_position = at
	get_viewport().push_input(motion, true)
	for pressed: bool in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = pressed
		event.position = at
		event.global_position = at
		get_viewport().push_input(event, true)
