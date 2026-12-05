(* CP-OIPC-001B-06: local filesystem Import verification; not run in CI. *)
args = Rest[$ScriptCommandLine];
If[Length[args] =!= 2,
  Print["FAIL: expected exactly corpus path and receipt path"];
  Exit[2]
];

corpusPath = ExpandFileName[args[[1]]];
receiptPath = ExpandFileName[args[[2]]];
expectedGitBlob = "04fe8c46d9088e105d829bf33b51f3be8024eb2f";
expectedSchema = "1.0.0";
expectedCampaign = "CP-OIPC-001B-MATH-ADVERSARIAL-03";

failReceipt[reason_] := Module[{r},
  r = <|
    "checkpoint" -> "CP-OIPC-001B-06",
    "status" -> "FAIL",
    "reason" -> ToString[reason, InputForm],
    "import_mode" -> "RawJSON",
    "corpus_path" -> corpusPath,
    "wolfram_version" -> $Version,
    "timestamp_utc" -> DateString[Now, {"ISODate", "T", "Time", "Z"}, TimeZone -> 0]
  |>;
  Export[receiptPath, r, "RawJSON"];
  Print[ExportString[r, "RawJSON"]];
  Exit[1]
];

If[!FileExistsQ[corpusPath], failReceipt["CORPUS_NOT_FOUND"]];
bytes = Quiet[Check[BinaryReadList[corpusPath, "Byte"], $Failed]];
If[bytes === $Failed, failReceipt["CORPUS_READ_FAILED"]];

gitObjectBytes = Join[
  ToCharacterCode["blob " <> ToString[Length[bytes]] <> FromCharacterCode[0], "UTF8"],
  bytes
];
actualGitBlob = ToLowerCase[Hash[ByteArray[gitObjectBytes], "SHA1", "HexString"]];
If[actualGitBlob =!= expectedGitBlob, failReceipt["CORPUS_GIT_BLOB_MISMATCH"]];

data = Quiet[Check[Import[corpusPath, "RawJSON"], $Failed]];
If[data === $Failed || !AssociationQ[data], failReceipt["RAWJSON_IMPORT_FAILED"]];

requiredTopLevel = {"schema_version", "campaign_id", "unicode_policy", "limits", "name_cases", "factorial_cases"};
If[!And @@ (KeyExistsQ[data, #] & /@ requiredTopLevel), failReceipt["TOP_LEVEL_SCHEMA_MISMATCH"]];
If[data["schema_version"] =!= expectedSchema, failReceipt["SCHEMA_VERSION_MISMATCH"]];
If[data["campaign_id"] =!= expectedCampaign, failReceipt["CAMPAIGN_ID_MISMATCH"]];
If[!AssociationQ[data["unicode_policy"]] || !AssociationQ[data["limits"]], failReceipt["POLICY_OR_LIMITS_SHAPE_MISMATCH"]];
If[!ListQ[data["name_cases"]] || !ListQ[data["factorial_cases"]], failReceipt["CASE_COLLECTION_SHAPE_MISMATCH"]];

nameCases = data["name_cases"];
factorialCases = data["factorial_cases"];
nameCount = Length[nameCases];
factorialCount = Length[factorialCases];

allCases = Join[nameCases, factorialCases];
If[!And @@ (AssociationQ[#] & /@ allCases), failReceipt["CASE_ENTRY_NOT_OBJECT"]];
If[!And @@ (KeyExistsQ[#, "test_id"] && StringQ[#["test_id"]] && StringLength[#["test_id"]] > 0 & /@ allCases),
  failReceipt["CASE_ID_MISSING"]
];
caseIDs = Lookup[allCases, "test_id"];
If[Length[DeleteDuplicates[caseIDs]] =!= Length[caseIDs], failReceipt["DUPLICATE_CASE_ID"]];
If[nameCount =!= 14 || factorialCount =!= 10, failReceipt["CASE_COUNT_MISMATCH"]];

receipt = <|
  "checkpoint" -> "CP-OIPC-001B-06",
  "status" -> "PASS",
  "import_mode" -> "RawJSON",
  "corpus_path" -> corpusPath,
  "corpus_git_blob_sha" -> actualGitBlob,
  "expected_corpus_git_blob_sha" -> expectedGitBlob,
  "schema_version" -> data["schema_version"],
  "campaign_id" -> data["campaign_id"],
  "name_case_count" -> nameCount,
  "factorial_case_count" -> factorialCount,
  "unique_case_ids" -> True,
  "wolfram_version" -> $Version,
  "timestamp_utc" -> DateString[Now, {"ISODate", "T", "Time", "Z"}, TimeZone -> 0]
|>;
Export[receiptPath, receipt, "RawJSON"];
Print[ExportString[receipt, "RawJSON"]];
