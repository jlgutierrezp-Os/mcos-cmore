(* CP-OIPC-001B-06A: exact-result and kernel-time reference runner. *)
args = Rest[$ScriptCommandLine];
If[Length[args] > 1, Print["FAIL: optional single receipt path expected"]; Exit[2]];
receiptPath = If[Length[args] == 1, ExpandFileName[args[[1]]], ""];
warmups = 5; repeats = 30;
expected = <|
 "normalize_name_nfc" -> "4a99557e4033c3539de2eb65472017cad5f9557f7a0625a09f1c3f6e2ba69c4c",
 "factorial_2000" -> "c742f99e050ee797f7eaa5bdb1e3a0c07f24bdfcf52189832d95cb94de5a0c7a",
 "bigint_multiply_4096" -> "e1815bf67714c167a2272b20c80ce925eb65a66f25795974b23a5e996dc81b1c",
 "rational_sum" -> "7206826ae4526e898501033e63cb18575ecde6abd66f2a2f398ca5c28935fd48"
|>;
workloads = <|
 "normalize_name_nfc" -> Function[{}, StringTrim[CharacterNormalize[FromCharacterCode[{32, 32, 101, 769, 32, 32}], "NFC"]]],
 "factorial_2000" -> Function[{}, IntegerString[Factorial[2000]]],
 "bigint_multiply_4096" -> Function[{}, IntegerString[(2^4096) (2^4096 - 1)]],
 "rational_sum" -> Function[{}, ToString[Together[123456789/98765431 + 314159265/271828183 - 161803398/141421357], InputForm]]
|>;
p95[x_List] := Sort[x][[Max[1, Ceiling[0.95 Length[x]]]]];
runOne[name_, fn_] := Module[{value, calcSamples, serialSamples, digest, bytes, conforms},
 Do[fn[], {warmups}];
 calcSamples = Table[First[AbsoluteTiming[fn[]]], {repeats}];
 value = fn[];
 bytes = ToCharacterCode[value, "UTF8"];
 digest = ToLowerCase[Hash[ByteArray[bytes], "SHA256", "HexString"]];
 serialized = StringJoin["{\"value\":\"", value, "\"}"];
 serializedBytes = ToCharacterCode[serialized, "UTF8"];
 serialSamples = Table[First[AbsoluteTiming[StringJoin["{\"value\":\"", value, "\"}"]]], {repeats}];
 responseSamples = Table[First[AbsoluteTiming[responseValue = fn[]; StringJoin["{\"value\":\"", responseValue, "\"}"]]], {repeats}];
 conforms = digest === expected[name];
 <|"calculation_seconds" -> <|"samples" -> calcSamples, "median" -> Median[calcSamples], "p95" -> p95[calcSamples]|>,
   "serialization_seconds" -> <|"samples" -> serialSamples, "median" -> Median[serialSamples], "p95" -> p95[serialSamples]|>,
   "response_seconds" -> <|"samples" -> responseSamples, "median" -> Median[responseSamples], "p95" -> p95[responseSamples]|>,
   "result_utf8_bytes" -> Length[bytes], "serialized_utf8_bytes" -> Length[serializedBytes],
   "result_sha256" -> digest,
   "expected_sha256" -> expected[name], "conforms" -> conforms|>
];
results = AssociationMap[runOne[#, workloads[#]] &, Keys[workloads]];
status = If[And @@ (TrueQ[#["conforms"]] & /@ Values[results]), "PASS", "FAIL"];
receipt = <|"checkpoint" -> "CP-OIPC-001B-06A", "profile" -> "CP-OIPC-LOCAL-BENCHMARK/1.0.0",
 "status" -> status, "engine" -> "wolfram",
 "runtime" -> <|"version" -> $Version, "system_id" -> $SystemID, "machine" -> $MachineName, "processor_count" -> $ProcessorCount|>,
 "configuration" -> <|"warmups" -> warmups, "repeats" -> repeats, "calculation_timer" -> "AbsoluteTiming", "serialization_timer" -> "AbsoluteTiming"|>,
 "workloads" -> results,
 "limitations" -> {"Kernel timings exclude evaluator transport and process startup.",
   "Serialization timings are separate from calculation timings.",
   "NFC case is finite and does not establish Unicode 18 conformance.",
   "No proof, production readiness, or Wolfram retirement claim."}|>;
If[receiptPath =!= "", Export[receiptPath, receipt, "RawJSON"]];
Print[ExportString[receipt, "RawJSON"]];
If[status =!= "PASS", Exit[1]];
