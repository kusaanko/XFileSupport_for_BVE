xof 0302txt 0032
Mesh {
 4;
 -2.0;0.0;6.0;,
 2.0;0.0;6.0;,
 2.0;0.0;0.0;,
 -2.0;0.0;0.0;;
 1;
 4;0,1,2,3;;

 MeshMaterialList {
  1;
  1;
  0;

  Material Testmaterial {
   1.0;1.0;1.0;1.0;;
   0.5;
   1.0;1.0;1.0;;
   0.0;0.0;0.0;;

   TextureFilename {
    "test_texture.png";
   }
  }
 }

 MeshNormals {
  1;
  0.0;1.0;0.0;;
  1;
  4;0,0,0,0;;
 }

 MeshTextureCoords {
  4;
  0.0;0.0;,
  1.0;0.0;,
  1.0;1.0;,
  0.0;1.0;;
 }
}
