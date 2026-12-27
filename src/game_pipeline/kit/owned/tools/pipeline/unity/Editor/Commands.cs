// Outils de game-pipeline, copiés dans .pipeline/unity par unity_run.py. Ils n'entrent jamais dans le projet lui-même.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

namespace GamePipeline
{
    public static class Commands
    {
        static string Argument(string name)
        {
            var arguments = Environment.GetCommandLineArgs();
            var at = Array.IndexOf(arguments, name);
            return at >= 0 && at + 1 < arguments.Length ? arguments[at + 1] : null;
        }

        static void Run(Func<bool> work)
        {
            var isOk = false;
            try { isOk = work(); }
            catch (Exception error) { Debug.LogException(error); }
            EditorApplication.Exit(isOk ? 0 : 1);
        }

        // ------------------------------------------------------------ export
        public static void Build() => Run(() =>
        {
            var target = (BuildTarget)Enum.Parse(typeof(BuildTarget), Argument("-pipelineTarget"));
            var scenes = EditorBuildSettings.scenes.Where(scene => scene.enabled).Select(scene => scene.path).ToArray();
            if (scenes.Length == 0) throw new Exception("Error: aucune scène dans la liste d'export du projet.");
            if (target == BuildTarget.WebGL)
                PlayerSettings.WebGL.decompressionFallback = true;  // Le jeu se lance quel que soit le réglage du site.
            var define = Argument("-pipelineDefine");
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = scenes,
                locationPathName = Argument("-pipelineOutput"),
                target = target,
                targetGroup = BuildPipeline.GetBuildTargetGroup(target),
                extraScriptingDefines = string.IsNullOrEmpty(define) ? Array.Empty<string>() : new[] { define },
            });
            return report.summary.result == BuildResult.Succeeded;
        });

        // ------------------------------------------------------------ images et coût des scènes
        [Serializable]
        class Shot
        {
            public string scene, camera, image, error;
            public int draw_calls, shadow_lights, materials;
            public long triangles;
            public List<string> problems = new();
        }

        public static void Shots() => Run(() =>
        {
            var shots = Argument("-pipelineScenes").Split(';').SelectMany(path => Visit(path, Argument("-pipelineOutput"))).ToList();
            File.WriteAllText(Argument("-pipelineReport"), "[" + string.Join(",", shots.Select(shot => JsonUtility.ToJson(shot))) + "]");
            return true;
        });

        static IEnumerable<Shot> Visit(string path, string folder)
        {
            if (!File.Exists(path)) return new[] { new Shot { scene = path, error = "scène introuvable" } };
            var roots = EditorSceneManager.OpenScene(path, OpenSceneMode.Single).GetRootGameObjects();
            T[] All<T>() where T : Component => roots.SelectMany(root => root.GetComponentsInChildren<T>(false)).ToArray();

            var far = new HashSet<Renderer>(All<LODGroup>().SelectMany(group => group.GetLODs().Skip(1)).SelectMany(lod => lod.renderers));
            var renderers = All<Renderer>().Where(item => item.enabled && !far.Contains(item)).ToArray();
            var materials = renderers.SelectMany(item => item.sharedMaterials).ToArray();
            var problems = new List<string>();
            long triangles = 0;
            foreach (var item in renderers)
            {
                if (item is not MeshRenderer && item is not SkinnedMeshRenderer) continue;
                var mesh = item is SkinnedMeshRenderer skinned ? skinned.sharedMesh : item.TryGetComponent<MeshFilter>(out var filter) ? filter.sharedMesh : null;
                if (mesh == null) { if (item.TryGetComponent<MeshFilter>(out _)) problems.Add($"{item.name} : maillage manquant"); continue; }
                for (var part = 0; part < mesh.subMeshCount; part++)
                    if (mesh.GetTopology(part) == MeshTopology.Triangles) triangles += mesh.GetIndexCount(part) / 3;
                if (item.sharedMaterials.Any(material => material == null)) problems.Add($"{item.name} : matière manquante");
                else if (item.sharedMaterials.Any(material => material.shader == null || material.shader.name == "Hidden/InternalErrorShader"))
                    problems.Add($"{item.name} : matière rose, shader incompatible");
            }
            foreach (var part in All<Transform>())
                if (GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(part.gameObject) > 0) problems.Add($"{part.name} : script manquant");

            var lights = All<Light>().Count(light => light.enabled && light.shadows != LightShadows.None && light.lightmapBakeType != LightmapBakeType.Baked);
            var result = new List<Shot>();
            foreach (var camera in All<Camera>().Where(camera => camera.enabled && camera.targetTexture == null))
            {
                var image = Path.Combine(folder, $"{Path.GetFileNameWithoutExtension(path)}_{camera.name}.png");
                Capture(camera, image);
                result.Add(new Shot
                {
                    scene = path, camera = camera.name, image = image, triangles = triangles, draw_calls = materials.Length, shadow_lights = lights,
                    materials = materials.Where(material => material != null).Distinct().Count(), problems = result.Count == 0 ? problems : new(),
                });
            }
            return result.Count > 0 ? result : new List<Shot> { new() { scene = path, error = "aucune caméra active" } };
        }

        static void Capture(Camera camera, string path)
        {
            var target = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            target.Create();
            var request = new RenderPipeline.StandardRequest { destination = target };
            if (GraphicsSettings.currentRenderPipeline != null && RenderPipeline.SupportsRenderRequest(camera, request))
                RenderPipeline.SubmitRenderRequest(camera, request);
            else
            {
                camera.targetTexture = target;
                camera.Render();
                camera.targetTexture = null;
            }
            RenderTexture.active = target;
            var picture = new Texture2D(target.width, target.height, TextureFormat.RGB24, false);
            picture.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0);
            picture.Apply();
            RenderTexture.active = null;
            File.WriteAllBytes(path, picture.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(picture);
            UnityEngine.Object.DestroyImmediate(target);
        }
    }
}
