# Contributing

Run `python3 -B -m unittest discover -s tests -v` from the repository root. Use synthetic JSON in bug reports. Include the Python version, expected decision, actual output and exit code. Please remove identifying data.

Open an issue before proposing a new policy field. For pull requests, explain the failure mode, add a boundary test and document compatibility with existing inputs. Changes need maintainer review. Do not attach secrets, production logs or executable samples.

## Security

For sensitive findings use GitHub private vulnerability reporting when available. Otherwise open a minimal request for a private contact channel without disclosing exploit details. This library trusts its caller and its input measurements. It does not authorize work or provide a sandbox.
