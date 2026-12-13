# Installation 路 kunlun-kl1-driver

Verify the three source hashes in [REPRODUCE](../REPRODUCE.md). Use the [build commands](../README.md#build-and-install) and inspect the module with `modinfo "$KL1_MODULE"`. The [installer](../scripts/install.sh) backs up the current module before replacing it. Record the backup location. The [uninstall script](../scripts/uninstall.sh) unloads the module. Follow the [recovery procedure](../REPRODUCE.md) to restore the saved module.
