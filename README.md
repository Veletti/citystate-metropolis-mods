# Citystate Metropolis mods

Source of my mods for [Citystate Metropolis](https://store.steampowered.com/app/2828020/), an Early Access city builder by Andy Sztark.
Ideas, design and in-game testing by **Veletti**. Made with the [official modding kit](https://github.com/Savoyan/citystate-metropolis-modding).

## Code mods (C# and Harmony)

| Mod | What it does | Workshop |
|---|---|---|
| M1. Visible Landmarks | Giant modded props stay visible when you zoom out | [Page](https://steamcommunity.com/sharedfiles/filedetails/?id=3863343443) |
| M2. Ordered Lots | Tidy rows of points in the point by point lot tool | [Page](https://steamcommunity.com/sharedfiles/filedetails/?id=3863532409) |
| M3. Two Entrances | Choose the pedestrian entrance and the parking ramp of each building | [Page](https://steamcommunity.com/sharedfiles/filedetails/?id=3863599290) |
| M4. City Monuments | Residents walk to see the monuments | [Page](https://steamcommunity.com/sharedfiles/filedetails/?id=3863719181) |

## Buildings (Blender Python)

| Mod | Workshop |
|---|---|
| 1. Family Houses | Not published yet |
| 2. Detached Houses | Not published yet |
| 3. Barcelona Eixample Blocks | [Page](https://steamcommunity.com/sharedfiles/filedetails/?id=3862675360) |
| 4. Sagrada Familia | [Page](https://steamcommunity.com/sharedfiles/filedetails/?id=3862681779) |
| 5. Torre Agbar | [Page](https://steamcommunity.com/sharedfiles/filedetails/?id=3863275883) |
| 6. Arc de Triomf | [Page](https://steamcommunity.com/sharedfiles/filedetails/?id=3863279311) |
| 7. La Pedrera | [Page](https://steamcommunity.com/sharedfiles/filedetails/?id=3863290064) |
| 8. Casa Batlló | [Page](https://steamcommunity.com/sharedfiles/filedetails/?id=3863337849) |

## Building from source

- **Code mods:** run `dotnet build -c Release` in the mod's `Source/Code` folder. The game's DLLs are not included. If your game is not in the default Steam folder, add `-p:GameDir="<game folder>"` (City Monuments and Two Entrances use `-p:ManagedDir="<game folder>\Citystate Metropolis_Data\Managed"` instead). Copy the DLL to the mod's root folder.
- **Detached Houses and Eixample Blocks** also contain a small code mod, built the same way.
- **Buildings:** run the script in `Source/Scripts` with Blender (made with Blender 5.x). It writes the models and, for houses and blocks, the textures. Then build the mod inside the game or with `-modbuild`.
- **Landmarks 5 to 8** share one script, `buildings/landmarks-script/generar_monumentos.py`. Choose one with `--monumento`.

Code comments are in English. In the Blender scripts, names, options and on-screen messages are still in Spanish.

## Not included

- Game files: DLLs, templates and texture atlases.
- Built packages (`.csmpkg`), models and textures that the scripts generate.
- `bar.png` and `bar_open.png` of City Monuments. They imitate the game's own buttons, and the mod needs them to start: copy them from the Workshop version.

This is a fan project, not affiliated with the game's developer.
