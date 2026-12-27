extends Node
## Tests des règles, sans interface. Lancés par : python tools/pipeline/guard.py --tests
## Ajouter une fonction _test_… qui finit par « return true », puis la citer dans _ready.

var _checks := 0
var _failures := 0


func _ready() -> void:
	for test: Callable in [
		_test_example,
	]:
		# Une erreur de script interrompt le test : il ne renvoie alors pas true.
		_check("%s va jusqu'au bout" % test.get_method(), test.call(), true)
	print("%d vérifications, %d échec(s)" % [_checks, _failures])
	get_tree().quit(1 if _failures > 0 else 0)


func _check(label: String, value: Variant, expected: Variant) -> void:
	_checks += 1
	if value != expected:
		_failures += 1
		print("ÉCHEC : %s : %s au lieu de %s" % [label, value, expected])


## À remplacer par les vraies règles du jeu.
func _test_example() -> bool:
	_check("la scène principale est réglée", ProjectSettings.get_setting("application/run/main_scene", "") != "", true)
	return true
