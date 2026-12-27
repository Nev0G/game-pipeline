using System.Linq;
using NUnit.Framework;
using UnityEditor;

/// Tests des règles, sans scène. Lancés par : python tools/pipeline/guard.py --tests
/// Pour tester le code du jeu, le ranger dans un dossier avec son propre .asmdef, puis citer ce nom
/// dans « references » de Rules.EditMode.asmdef : un test ne voit pas le code sans .asmdef.
public class RulesTest
{
    [Test]
    public void Le_jeu_a_une_premiere_scene()
    {
        Assert.That(EditorBuildSettings.scenes.Any(scene => scene.enabled), Is.True, "Ajouter une scène à la liste d'export du projet.");
    }
}
