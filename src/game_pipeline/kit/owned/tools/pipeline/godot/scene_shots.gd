extends SceneTree
## Ouvre chaque scène, prend une image par caméra 3D et mesure ce qui est dessiné.
## Lancé par tools/pipeline/scene_shots.py, jamais importé par le jeu.

const WARMUP := 40  # Images laissées au jeu pour charger, éclairer et poser ses objets.


func _initialize() -> void:
	var options: Dictionary = JSON.parse_string(OS.get_cmdline_user_args()[0])
	var report: Array = []
	for path: String in options.scenes:
		report.append_array(await _visit(path, options.out))
	var file := FileAccess.open(options.report, FileAccess.WRITE)
	file.store_string(JSON.stringify(report))
	file.close()
	quit()


func _visit(path: String, out: String) -> Array:
	var name := path.get_file().get_basename()
	if not ResourceLoader.exists(path) or change_scene_to_file(path) != OK:
		return [{"scene": path, "error": "scène introuvable ou illisible"}]
	for i in WARMUP:
		await process_frame
	if current_scene == null:
		return [{"scene": path, "error": "la scène ne s'est pas ouverte"}]
	var cameras := current_scene.find_children("*", "Camera3D", true, false)
	if current_scene is Camera3D:
		cameras.append(current_scene)
	var shadows := 0
	for light: Light3D in current_scene.find_children("*", "Light3D", true, false):
		shadows += int(light.is_visible_in_tree() and light.shadow_enabled)
	var result: Array = []
	for camera: Camera3D in cameras if not cameras.is_empty() else [null]:
		if camera != null:
			camera.make_current()
		for i in 5:
			await process_frame
		await RenderingServer.frame_post_draw
		var file := "%s/%s%s.png" % [out, name, "" if camera == null else "_" + camera.name]
		root.get_texture().get_image().save_png(file)
		result.append({"scene": path, "camera": "" if camera == null else str(camera.name), "image": file, "shadow_lights": shadows,
			"triangles": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
			"draw_calls": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)})
	return result
