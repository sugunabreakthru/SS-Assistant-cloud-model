import sys
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Ensure backend root is on sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from llm.s1_service import S1Service, s1_service


def run_all_tests():
    print("=" * 70)
    print("  SAKTHI SUGARS AI - S1-MINI VOICE NORMALIZATION TEST SUITE")
    print("=" * 70)

    test_cases = [
        {
            "id": 1,
            "category": "Normal Sentence",
            "input": "what is the total sugar production for this season",
            "check": lambda out: "sugar production" in out.lower() and len(out) > 0,
        },
        {
            "id": 2,
            "category": "Filler Words Removal",
            "input": "uh tell me the division names available in the system",
            "check": lambda out: not out.lower().startswith("uh") and "division names" in out.lower(),
        },
        {
            "id": 3,
            "category": "Repeated Words / Stuttering",
            "input": "compare this year's cane cane crushing with the the previous year",
            "check": lambda out: "cane cane" not in out.lower() and "the the" not in out.lower() and "cane crushing" in out.lower(),
        },
        {
            "id": 4,
            "category": "Business Terminology Preservation",
            "input": "show weighment details for ryots registered in Sakthinagar",
            "check": lambda out: "weighment" in out.lower() and "ryots" in out.lower() and "sakthinagar" in out.lower(),
        },
        {
            "id": 5,
            "category": "Sugarcane Terminology Preservation",
            "input": "what is the ratoon crop extent and cane supplied yield for season 2024-25",
            "check": lambda out: "ratoon" in out.lower() and "cane supplied" in out.lower() and "extent" in out.lower(),
        },
        {
            "id": 6,
            "category": "Division-related Question",
            "input": "uh compare crushing performance for Sivaganga and Modakurichi divisions",
            "check": lambda out: "sivaganga" in out.lower() and "modakurichi" in out.lower() and "crushing" in out.lower(),
        },
        {
            "id": 7,
            "category": "Rainfall-related Question",
            "input": "which divisions had below normal rainfall during last monsoon",
            "check": lambda out: "below normal rainfall" in out.lower() and "divisions" in out.lower(),
        },
        {
            "id": 8,
            "category": "Crushing & Recovery Question",
            "input": "uh what is the average recovery percentage and brix purity",
            "check": lambda out: "recovery percentage" in out.lower() and "brix" in out.lower(),
        },
        {
            "id": 9,
            "category": "Bilingual Tamil Auto-Correction & Normalization",
            "input": "சிவகங்கை பிரிவில் இந்த ஆண்டு கரும்பு அரைவை எவ்வளவு",
            "check": lambda out: "sivaganga" in out.lower() and "cane crushing" in out.lower(),
        },
        {
            "id": 10,
            "category": "Bilingual Tanglish Speech Normalization",
            "input": "uh Sivaganga branch la total cane crushing evvalavu",
            "check": lambda out: not out.lower().startswith("uh") and "sivaganga" in out.lower() and "cane crushing" in out.lower(),
        },
        {
            "id": 11,
            "category": "Empty / Whitespace Input",
            "input": "   ",
            "check": lambda out: out == "",
        },
        {
            "id": 12,
            "category": "Fallback on Service Exception",
            "input": "give me the list of active cane varieties",
            "custom_runner": True,
        },
    ]

    passed = 0
    total = len(test_cases)

    for tc in test_cases:
        test_id = tc["id"]
        category = tc["category"]
        raw_input = tc["input"]

        print(f"\n[Test {test_id:02d}] {category}")
        print(f"  Input:  '{raw_input}'")

        if tc.get("custom_runner"):
            # Test 12: simulate total service error and verify fallback to raw text
            dummy_service = S1Service()
            dummy_service._neural_normalize = lambda t: ""
            dummy_service._clean_speech_heuristics = lambda t: (_ for _ in ()).throw(RuntimeError("Simulated Failure"))
            fallback_res = dummy_service.normalize_transcript(raw_input)
            print(f"  Output: '{fallback_res}'")
            if fallback_res == raw_input:
                print("  Result: [PASS] (Successfully fell back to original transcript)")
                passed += 1
            else:
                print("  Result: [FAIL]")
        else:
            normalized = s1_service.normalize_transcript(raw_input)
            print(f"  Output: '{normalized}'")

            if tc["check"](normalized):
                print("  Result: [PASS]")
                passed += 1
            else:
                print("  Result: [FAIL] Output did not satisfy condition")

    print("\n" + "=" * 70)
    print(f"  TEST SUMMARY: {passed}/{total} PASSED ({passed / total * 100:.1f}%)")
    print("=" * 70)

    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
