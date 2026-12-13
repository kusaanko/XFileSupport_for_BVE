"""手書きの .x 入力から Blender に読み込まれたメッシュを確認する。

Check meshes imported into Blender from hand-written text .x fixtures.
"""

from pathlib import Path

import bpy
import pytest
from src.direct_x import TextXParser


INPUTS = Path(__file__).with_name("inputs") / "directx_text"


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (
            "Mesh {\n 3; 0;0;0;",
            "Mesh vertices and face count: expected 10 numeric values, 3 available",
        ),
        (
            "Mesh { 0; 1; 3; 0, 1; }",
            "Mesh face indices: expected 3 numeric values, 2 available",
        ),
        ("Frame { FrameTransformMatrix", "expected '{'"),
        ("template Example { # no closing brace", "expected closing brace"),
        ("Mesh { 0; 0;", "Unclosed or unexpected brace"),
    ],
)
def test_text_parse_error_has_location(content, message):
    """不正なテキストの原因と位置を報告する。"""
    with pytest.raises(ValueError) as error:
        TextXParser(content).parse()
    assert "Text X parse error at line " in str(error.value)
    assert "column " in str(error.value)
    assert message in str(error.value)


@pytest.mark.parametrize("encoding", ["utf-8", "cp932"])
def test_import_text_encoding(scene, tmp_path, encoding):
    """UTF-8 と CP932 の文字列を含むテキストを読み込む。"""
    content = (INPUTS / "triangle.x").read_text(encoding="ascii")
    path = tmp_path / "encoded.x"
    path.write_bytes((content + "\n# 日本語\n").encode(encoding))
    assert getattr(bpy.ops, "import").directx_x_for_bve(
        filepath=str(path), remove_all=False
    ) == {"FINISHED"}
    assert sum(len(obj.data.polygons) for obj in scene.objects) == 1


def test_import_slash_comments(scene, tmp_path):
    """各位置のスラッシュコメントを読み飛ばす。"""
    content = (INPUTS / "triangle.x").read_text(encoding="ascii")
    content = content.replace("Mesh", "// { ignored\nMesh", 1)
    content = content.replace("{", "{ // } ignored", 1)
    content = content.replace("3;", "3; // vertices", 1)
    path = tmp_path / "comments.x"
    path.write_text(content, encoding="ascii")
    assert getattr(bpy.ops, "import").directx_x_for_bve(
        filepath=str(path), remove_all=False
    ) == {"FINISHED"}
    assert sum(len(obj.data.polygons) for obj in scene.objects) == 1


def import_text(filename, *, scale=1.0):
    operator = getattr(bpy.ops, "import").directx_x_for_bve
    return operator(
        filepath=str(INPUTS / filename),
        remove_all=False,
        scale=scale,
        gamma_correction=False,
    )


@pytest.mark.parametrize(
    ("filename", "frame_name"),
    [
        ("triangle.x", None),
        ("comments.x", None),
        ("templates.x", None),
        ("mixed_separators.x", None),
        ("unnamed_frame.x", None),
        ("named_frame.x", "NamedFrame0"),
        ("unnamed_material.x", None),
        ("compact_exponents.x", None),
        ("extension_block.x", None),
    ],
    ids=[
        "plain",
        "comments",
        "templates",
        "mixed-separators",
        "unnamed-frame",
        "named-frame",
        "unnamed-material",
        "compact-exponents",
        "extension-block",
    ],
)
def test_import_triangle(scene, filename, frame_name):
    """三角形の軸変換、倍率、頂点順、UV の V 反転、マテリアルを確認する。

    コメントやテンプレート宣言を含む入力でも、同じ三角形になることを確認する。
    区切り文字のカンマとセミコロンが混在する入力も確認する。
    空の無名 Frame に続く無名 Frame から三角形を1つ読み込めることを確認する。
    名前付き Frame では、その名前がオブジェクト名に使われることも確認する。
    無名 Material でも面にマテリアルが割り当てられ、色が保持されることを確認する。
    指数表記を使った詰めた書式や、入れ子の拡張ブロックに続くメッシュも確認する。

    Check axis conversion, scale, winding, flipped V coordinates, and material
    with plain input, comments, template declarations, or mixed separators.
    Also check that an empty unnamed Frame followed by another unnamed Frame
    yields the single triangle inside the second frame.
    For a named Frame, verify that its name is used for the Blender object.
    For an unnamed Material, verify that the face receives its material color.
    Also cover compact scientific notation and a mesh after a nested extension block.
    """
    assert import_text(filename, scale=2.0) == {"FINISHED"}

    (obj,) = scene.objects
    if frame_name is not None:
        assert obj.name == frame_name
    mesh = obj.data
    (face,) = mesh.polygons
    assert [tuple(mesh.vertices[i].co) for i in face.vertices] == [
        (0.0, -6.0, 8.0),
        (4.0, 0.0, 0.0),
        (0.0, 0.0, 0.0),
    ]
    assert [tuple(uv.vector) for uv in mesh.uv_layers.active.uv] == [
        (0.0, 0.0),
        (1.0, 1.0),
        (0.0, 1.0),
    ]
    (material,) = mesh.materials
    assert mesh.materials[face.material_index] == material
    shader = material.node_tree.nodes.get("Principled BSDF")
    assert tuple(shader.inputs["Base Color"].default_value) == (1.0, 0.0, 0.0, 1.0)


def test_import_duplicate_positions_preserves_uv_seam(scene):
    """重複座標を統合しつつ、共有頂点の面ごとの UV が残ることを確認する。

    Check that welding coincident vertices preserves UVs on each face corner.
    """
    assert import_text("uv_seam.x") == {"FINISHED"}

    (obj,) = scene.objects
    mesh = obj.data
    assert len(mesh.vertices) == 4
    assert len(mesh.polygons) == 2
    shared_vertex = next(v.index for v in mesh.vertices if tuple(v.co) == (1, 0, 0))
    uvs = mesh.uv_layers.active.uv
    assert {
        tuple(uvs[loop.index].vector)
        for loop in mesh.loops
        if loop.vertex_index == shared_vertex
    } == {(0.5, 1.0), (0.75, 1.0)}


def test_import_multiple_materials(scene):
    """面の順序と異なるマテリアル番号を読み込み、面と色の対応を確認する。

    Verify that face colors follow material indices even when their orders differ.
    """
    assert import_text("multiple_materials.x") == {"FINISHED"}
    assert len(scene.objects) == 2

    faces_by_color = {}
    for obj in scene.objects:
        mesh = obj.data
        (face,) = mesh.polygons
        material = mesh.materials[face.material_index]
        shader = material.node_tree.nodes.get("Principled BSDF")
        color = tuple(shader.inputs["Base Color"].default_value)
        faces_by_color[color] = {tuple(mesh.vertices[i].co) for i in face.vertices}

    assert faces_by_color == {
        (1, 0, 0, 1): {(1, 0, 0), (1, 0, 1), (0, 0, 1)},
        (0, 0, 1, 1): {(0, 0, 0), (1, 0, 0), (0, 0, 1)},
    }


@pytest.mark.parametrize(
    "forward_reference", [False, True], ids=["declared", "forward"]
)
def test_import_named_material_reference(scene, tmp_path, forward_reference):
    """名前で参照したマテリアルが面に割り当てられることを確認する。

    Check that the face receives the named material selected by the reference.
    """
    path = INPUTS / "material_reference.x"
    if forward_reference:
        header, declarations_and_mesh = path.read_text(encoding="ascii").split("\n", 1)
        declarations, mesh = declarations_and_mesh.split("Mesh Triangle", 1)
        path = tmp_path / path.name
        path.write_text(
            f"{header}\nMesh Triangle{mesh}{declarations}", encoding="ascii"
        )

    assert import_text(path) == {"FINISHED"}

    (obj,) = scene.objects
    (face,) = obj.data.polygons
    material = obj.data.materials[face.material_index]
    assert material.name == "ReferencedRed"
    shader = material.node_tree.nodes.get("Principled BSDF")
    assert tuple(shader.inputs["Base Color"].default_value) == (1.0, 0.0, 0.0, 1.0)


def test_import_empty_mesh(scene):
    """頂点も面もないメッシュを読み込み、オブジェクトが作られないことを確認する。

    Check that a mesh with zero vertices and faces creates no objects.
    """
    assert import_text("empty_mesh.x") == {"FINISHED"}
    assert len(scene.objects) == 0


def test_import_normals_when_merged_vertices_degenerate_a_face(scene, tmp_path):
    """頂点の統合で同じ頂点を繰り返し参照する面が除去され、残った面のカスタム法線が保たれることを確認する。

    Check that vertex merging removes the face with a repeated vertex and
    preserves the custom normals of the remaining face.
    """
    path = tmp_path / "degenerate_face.x"
    path.write_text(
        "xof 0302txt 0032\n"
        "Mesh {\n"
        " 4; 0;0;0;, 0;0;0;, 1;0;0;, 0;1;0;;\n"
        " 2; 3;0,1,2;, 3;0,2,3;;\n"
        " MeshNormals { 2; 0;0;1;, 1;0;0;; 2; 3;0,0,0;, 3;1,1,1;; }\n"
        "}\n",
        encoding="ascii",
    )

    assert getattr(bpy.ops, "import").directx_x_for_bve(
        filepath=str(path), remove_all=False
    ) == {"FINISHED"}
    (obj,) = scene.objects
    assert len(obj.data.polygons) == 1
    assert obj.data.has_custom_normals
    assert "X Import Normals" not in obj.data.attributes
    for normal in obj.data.corner_normals:
        assert tuple(normal.vector) == pytest.approx((1, 0, 0), abs=0.001)


@pytest.mark.parametrize(
    "normal_face",
    ["3;0,0,1;", "2;0,0;", "3;0,0,-1;"],
    ids=["out-of-range", "too-few-corners", "negative-index"],
)
def test_import_invalid_normal_indices_uses_calculated_normals(
    scene, tmp_path, normal_face
):
    """法線インデックスに不整合があっても、各面を自動計算法線で読み込むことを確認する。

    Check that faces import with calculated normals when normal indices are invalid.
    """
    path = tmp_path / "invalid_normals.x"
    path.write_text(
        "xof 0302txt 0032\n"
        "Mesh {\n"
        " 4; 0;0;0;, 1;0;0;, 0;1;0;, 1;1;0;;\n"
        " 2; 3;0,1,2;, 3;1,3,2;;\n"
        f" MeshNormals {{ 1; 1;0;0;; 2; 3;0,0,0;, {normal_face}; }}\n"
        " MeshMaterialList { 2; 2; 0,1;;\n"
        "  Material { 1;0;0;1;; 1; 0;0;0;; 0;0;0;; }\n"
        "  Material { 0;1;0;1;; 1; 0;0;0;; 0;0;0;; }\n"
        " }\n"
        "}\n",
        encoding="ascii",
    )

    assert getattr(bpy.ops, "import").directx_x_for_bve(
        filepath=str(path), remove_all=False
    ) == {"FINISHED"}
    assert len(scene.objects) == 2
    for obj in scene.objects:
        assert len(obj.data.polygons) == 1
        assert not obj.data.has_custom_normals


def test_import_invalid_header(scene):
    """不正なヘッダーを拒否し、オブジェクトを作らないことを確認する。

    Reject an invalid header without creating objects.
    """
    with pytest.raises(RuntimeError, match="This file is not X file"):
        import_text("invalid_header.x")
    assert len(scene.objects) == 0
