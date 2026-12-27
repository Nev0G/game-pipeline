// Joueur imprévisible : clique et appuie au hasard dans la première scène du jeu. Échoue si plus rien ne bouge,
// ou si le jeu écrit une erreur. Réglages : variables PIPELINE_SEED et PIPELINE_STEPS.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using UnityEngine.UIElements;
#if PIPELINE_UGUI
using UnityEngine.EventSystems;
#endif
#if PIPELINE_INPUT
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
#endif

namespace GamePipeline
{
    public class MonkeyTest
    {
        /// Boutons qui quittent le jeu ou ouvrent un site.
        static readonly string[] Forbidden = { "quitter", "quit", "exit", "ouvrir", "open" };
        /// Actions sans aucun changement à l'écran avant de déclarer un blocage.
        const int Patience = 400;

        System.Random _random;

        static int Setting(string name, int normal) => int.TryParse(Environment.GetEnvironmentVariable(name), out var value) ? value : normal;

        [UnityTest, Timeout(1_200_000)]
        public IEnumerator Le_jeu_ne_se_bloque_pas()
        {
            Assert.That(Application.productName, Is.EqualTo("Pipeline Tests"), "À lancer par unity_run.py, qui met les sauvegardes à l'abri.");
            Assert.That(SceneManager.sceneCountInBuildSettings, Is.GreaterThan(0), "Aucune scène dans la liste d'export du projet.");
            _random = new System.Random(Setting("PIPELINE_SEED", 1));
            UnityEngine.Random.InitState(Setting("PIPELINE_SEED", 1));
            yield return SceneManager.LoadSceneAsync(0);
            PrepareInput();
            int last = 0, idle = 0, steps = Setting("PIPELINE_STEPS", 3000);
            for (var step = 0; step < steps; step++)
            {
                Act();
                yield return null;
                Release();
                yield return null;
                var now = State();
                idle = now == last ? idle + 1 : 0;
                last = now;
                if (idle > Patience) Assert.Fail($"Rien n'a changé pendant {Patience} actions (étape {step}).");
            }
        }

        void Act()
        {
            var buttons = Buttons();
            if (buttons.Count > 0 && _random.NextDouble() < 0.6) buttons[_random.Next(buttons.Count)]();
            else PressSomething();
        }

        static bool IsForbidden(string text) => text != null && Forbidden.Contains(text.Trim().ToLowerInvariant());

        /// Un clic par bouton visible et actif, uGUI ou UI Toolkit.
        static List<Action> Buttons()
        {
            var found = new List<Action>();
#if PIPELINE_UGUI
            foreach (var item in UnityEngine.UI.Selectable.allSelectablesArray)
            {
                if (!item.IsActive() || !item.IsInteractable()) continue;
                var label = item.GetComponentInChildren<TMPro.TMP_Text>();
                if (label != null && IsForbidden(label.text)) continue;
                var target = item.gameObject;
                found.Add(() => ExecuteEvents.Execute(target, new PointerEventData(EventSystem.current), ExecuteEvents.pointerClickHandler));
            }
#endif
            foreach (var document in Active<UIDocument>())
                document.rootVisualElement?.Query<Button>().ForEach(button =>
                {
                    if (!button.enabledInHierarchy || button.resolvedStyle.display == DisplayStyle.None || IsForbidden(button.text)) return;
                    found.Add(() =>
                    {
                        using var submit = NavigationSubmitEvent.GetPooled();
                        submit.target = button;
                        button.SendEvent(submit);
                    });
                });
            return found;
        }

        static IEnumerable<T> Active<T>() where T : Component
        {
            for (var i = 0; i < SceneManager.sceneCount; i++)
                foreach (var root in SceneManager.GetSceneAt(i).GetRootGameObjects())
                    foreach (var item in root.GetComponentsInChildren<T>(false))
                        yield return item;
        }

        /// Ce que le joueur voit : positions et textes.
        static int State()
        {
            var hash = new HashCode();
            foreach (var part in Active<Transform>())
            {
                hash.Add(part.position);
                hash.Add(part.rotation);
#if PIPELINE_UGUI
                if (part.TryGetComponent<TMPro.TMP_Text>(out var text)) hash.Add(text.text);
#endif
            }
            foreach (var document in Active<UIDocument>())
                document.rootVisualElement?.Query<TextElement>().ForEach(element => hash.Add(element.text));
            return hash.ToHashCode();
        }

#if PIPELINE_INPUT
        static readonly Key[] Keys =
        {
            Key.W, Key.A, Key.S, Key.D, Key.UpArrow, Key.DownArrow, Key.LeftArrow, Key.RightArrow, Key.Space, Key.E, Key.F, Key.Q, Key.R,
            Key.LeftShift, Key.LeftCtrl, Key.Enter, Key.Escape, Key.Tab, Key.Digit1, Key.Digit2,
        };
        Keyboard _keyboard;
        Mouse _mouse;

        void PrepareInput()
        {
            // La copie du projet est seule concernée : le jeu reçoit les touches même sans fenêtre au premier plan.
            InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
            InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            _keyboard = InputSystem.AddDevice<Keyboard>("Clavier du singe");
            _mouse = InputSystem.AddDevice<Mouse>("Souris du singe");
        }

        void PressSomething()
        {
            if (_random.NextDouble() < 0.7)
            {
                InputSystem.QueueStateEvent(_keyboard, new KeyboardState(Keys[_random.Next(Keys.Length)], Keys[_random.Next(8)]));
                return;
            }
            var state = new MouseState
            {
                position = new Vector2(_random.Next(Mathf.Max(1, Screen.width)), _random.Next(Mathf.Max(1, Screen.height))),
                delta = new Vector2(_random.Next(-40, 41), _random.Next(-40, 41)),
            };
            InputSystem.QueueStateEvent(_mouse, state.WithButton(_random.NextDouble() < 0.8 ? UnityEngine.InputSystem.LowLevel.MouseButton.Left : UnityEngine.InputSystem.LowLevel.MouseButton.Right));
        }

        void Release()
        {
            InputSystem.QueueStateEvent(_keyboard, new KeyboardState());
            InputSystem.QueueStateEvent(_mouse, new MouseState { position = _mouse.position.ReadValue() });
        }

        [TearDown]
        public void RemoveDevices()
        {
            if (_keyboard != null) InputSystem.RemoveDevice(_keyboard);
            if (_mouse != null) InputSystem.RemoveDevice(_mouse);
        }
#else
        void PrepareInput() { }
        void PressSomething() { }  // Ancien système d'entrées : impossible à simuler, le singe ne touche que les boutons.
        void Release() { }
#endif
    }
}
