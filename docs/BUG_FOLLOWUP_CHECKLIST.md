# Bug Follow-up Checklist

## Triage
- Capture bug title, endpoint/screen, and exact steps.
- Mark severity:
  - P0: auth/data loss/security break
  - P1: core flow broken (listing/chat/posting)
  - P2: workaround exists
  - P3: cosmetic

## Reproduction Template
- Environment: local/staging/prod
- User type: buyer/seller/admin
- Input payload
- Expected result
- Actual result
- Error response/body

## Fix Verification
- Add or update a pytest case in `tests/test_api.py`.
- Manually test UI flow in browser.
- Confirm no unrelated route broke.

## Release Note Format
- Bug ID:
- Root cause:
- Files changed:
- Test evidence:
- Rollback plan:
