[![Linux GCC](https://github.com/sintef-ocean/conan-ipopt/workflows/Linux%20GCC/badge.svg)](https://github.com/sintef-ocean/conan-ipopt/actions?query=workflow%3A"Linux+GCC")

[Conan.io](https://conan.io) recipe for [ipopt](http://github.com/coin-or/Ipopt).

## How to get this package

1. Add remote to conan's package [remotes](https://docs.conan.io/2/reference/commands/remote.html)

   ```bash
   $ conan remote add sintef https://package.smd.sintef.no
   ```

For details on how to use conan, please consult [Conan.io docs](http://docs.conan.io/en/latest/)

## Package options

Option | Default | Allowed
---|---|---
shared  | True | [True, False]
fPIC | True | [True, False]
with_asl | True | [True, False]
with_hsl | False | [True, False]
with_mumps | True | [True, False]
with_spral | True | [True, False]

`with_hsl` uses the `coinhsl/[>=2014.01.10]@sintef/stable` requirement. Take a look at its
readme regarding HSL source, [coinhsl](https://github.com/sintef-ocean/conan-coinhsl).


## Known recipe issues

  - This recipe has not been tested on Windows and is likely to fail.
