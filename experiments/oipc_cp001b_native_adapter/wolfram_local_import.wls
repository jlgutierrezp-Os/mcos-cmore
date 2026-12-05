(* CP-OIPC-001B-06: local filesystem Import verification; not run in CI. *)
args = Rest[$ScriptCommandLine];
If[Length[args] < 2, Print["FAIL: expected corpus path and receipt path"]; Exit[2]];
corpusPath = ExpandFileName[args[[1]]];
receiptPath = ExpandFileName[args[[2]]];
expectedGitBlob = "04fe8c46d9088e105d829bf33b51f3be8024eb2f";
bytes = BinaryReadList[corpusPath, "Byte"];
gitObjectBytes = Join[ToCharacterCode["blob " <> ToString[Length[bytes]] <> FromCharacterCode[0], "UTF8"], bytes];
actualGitBlob = ToLowerCase[Hash[ByteArray[gitObjectBytes], "SHA1", "HexString"]];
data = Import[corpusPath, "RawJSON"];
shapeOK = AssociationQ[data] && KeyExistsQ[data, "name_cases"] && KeyExistsQ[data, "factorial_cases"];
nameCount = If[shapeOK, Length[data["name_cases"]], -1];
factorialCount = If[shapeOK, Length[data["factorial_cases"]], -1];
hashOK = actualGitBlob === expectedGitBlob;
status = If[shapeOK && hashOK && nameCount == 14 && factorialCount == 10, "PASS", "FAIL"];
receipt = <|
  "checkpoint" -> "CP-OIPC-001B-06",
  "status" -> status,
  "import_mode" -> "RawJSON",
  "corpus_path" -> corpusPath,
  "corpus_git_blob_sha" -> actualGitBlob,
  "expected_corpus_git_blob_sha" -> expectedGitBlob,
  "name_case_count" -> nameCount,
  "factorial_case_count" -> factorialCount,
  "wolfram_version" -> $Version,
  "timestamp_utc" -> DateString[Now, {"ISODate", "T", "Time", "Z"}]
|>;
Export[receiptPath, receipt, "RawJSON"];
Print[ExportString[receipt, "RawJSON"]];
If[status =!= "PASS", Exit[1]];
