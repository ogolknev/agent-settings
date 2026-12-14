# Choosing the distinguishing detail

## A name that clarifies the contract

Consider the call `retry(request, 3)`. The implementation and test show that it sends the request immediately and may try twice more. A named option, `{maxAttempts: 3}`, conveys that contract. If the first attempt has already happened outside the function and the option limits additional calls, `maxRetries` is more precise.

Try the value `1`. With `maxAttempts: 1`, the request runs once. With `maxRetries: 1`, it can run again after the first failure. If the name comes from a wire format, you can start by renaming the local value after parsing. Changing the protocol also requires a compatibility decision.

## Documents in the same directory

Imagine a new teammate sees `setup.md` and `start.md`. Both could cover first use. Check the contents. If one explains how to prepare the environment and the other how to run an already configured app, `setup-environment.md` and `run-locally.md` make the choice clearer. If both describe first use, resolve that ambiguity before promising a distinction in the names.

## A skill in a list

A skill called `playwright` might write tests, run them, or inspect a live page. In a list containing all three, `write-playwright-tests` identifies the task. If the tool is fixed across all choices and users only need to distinguish writing tests from running them, `write-tests` may suffice.

## Sources

- [Swift API Design Guidelines](https://www.swift.org/documentation/api-design-guidelines/#fundamentals) evaluates names at their use sites, where the reader already has some context.
- [Go, Package names](https://go.dev/blog/package-names) considers how the package name reads together with the exported identifier.
- [Google, Headings and titles](https://developers.google.com/style/headings) connects descriptive, distinct titles to navigation.
- [GOV.UK, Naming your service](https://www.gov.uk/service-manual/design/naming-your-service) tests names against the task and the language people use for it.
