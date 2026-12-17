## What changed and why

<!-- One paragraph is enough. -->

## Impact

- [ ] Analysis results or default parameters changed
- [ ] Paper templates / figures / CSS changed
- [ ] Documentation changed
- [ ] Demo output (`examples/demo_output`) regenerated
- [ ] No runtime dependency or network call added

## Tests run

```bash
python -m unittest discover -s tests -v
python -m author_persona validate --corpus corpus/demo
```

## Checklist

- [ ] Claims remain about an implied author, not a real person's diagnosis
- [ ] References and metadata are verified
- [ ] No private, unauthorised or personal text is included
- [ ] New or changed behaviour is covered by tests
