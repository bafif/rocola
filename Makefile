# Rocola — orquestación del build
# Uso rápido:
#   make rootfs     # construye la imagen de contenedor del SO (Podman, FROM i386/debian:bookworm)
#   make image      # rootfs -> out/rocola-i386.img (booteable BIOS + UEFI x64)
#   make release VERSION=vX.Y.Z   # copia la imagen como .iso, con su checksum
#   make flash DEV=/dev/sdX   # escribe la imagen al pendrive (¡destructivo!)
#   make app-run    # corre la UI de la rocola localmente (dev)
#   make app-test   # tests de la app (pytest, con uv)
#   make app-lint   # lint de la app (ruff, con uv)
#   make pc-test    # tests del programa para Windows y Linux
#   make os-test    # tests de los scripts del SO (sin root)
#   make clean      # borra artefactos de build

SHELL := /bin/bash
ARCH ?= i386
SUITE ?= bookworm
OS_IMAGE ?= rocola-os:$(SUITE)-$(ARCH)
OUT ?= out
IMG ?= $(OUT)/rocola-$(ARCH).img
ROOTFS_TAR ?= $(OUT)/rootfs.tar
RELEASE_DIR ?= $(OUT)/release

# Cada build deja sin nombre las capas del anterior y Podman no las borra solo: se acumulan hasta llenar el disco.
# Las de menos de un día quedan, porque sirven de caché y pueden ser de un build en curso.
PRUNE_LAYERS = podman image prune -f --filter until=24h >/dev/null || true

.DEFAULT_GOAL := help

.PHONY: help
help: ## Muestra esta ayuda
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

$(OUT):
	mkdir -p $(OUT)

# La música de os/rootfs-overlay/opt/rocola/music entra solo con WITH_MUSIC=1 (tu propia imagen).
MUSIC_IGNORE = $(if $(WITH_MUSIC),--ignorefile $(OUT)/with-music.ignore)
.PHONY: rootfs
rootfs: | $(OUT) ## Construye la imagen de contenedor del SO (Podman); WITH_MUSIC=1 suma tu música
	grep -v 'rootfs-overlay/opt/rocola/music' .containerignore > $(OUT)/with-music.ignore
	podman build --platform linux/386 -t $(OS_IMAGE) $(MUSIC_IGNORE) -f os/Containerfile .
	$(PRUNE_LAYERS)

# Asegura que la imagen del SO exista, SIN forzar un rebuild en cada `make image`.
# (Si `export`/`image` dependieran del target `rootfs`, se reconstruiría la imagen
#  cada vez. Con esto sólo se construye si falta; para forzar: `make rootfs`.)
.PHONY: ensure-os
ensure-os: | $(OUT)
	@if ! podman image exists $(OS_IMAGE); then \
		echo "Imagen $(OS_IMAGE) no existe; construyendo…"; $(MAKE) rootfs; \
	else echo "Usando $(OS_IMAGE) existente (usá 'make rootfs' para reconstruir)"; fi

# Exporta a un .tmp y lo renombra solo si salió bien: si el export falla, make se corta
# en vez de seguir con el rootfs.tar de un build anterior (o con uno a medias).
.PHONY: export
export: ensure-os ## Exporta el rootfs de la imagen del SO a un tar
	cid=$$(podman create --platform linux/386 $(OS_IMAGE)) && \
	trap 'podman rm -f $$cid >/dev/null; rm -f $(ROOTFS_TAR).tmp' EXIT && \
	podman export $$cid -o $(ROOTFS_TAR).tmp && \
	mv -f $(ROOTFS_TAR).tmp $(ROOTFS_TAR)

# El builder no monta nada del repo: el rootfs entra con `podman cp` y la imagen sale igual, así ningún
# contenedor escribe en el repo.
.PHONY: image
image: export ## Arma la imagen booteable rocola-i386.img (híbrida BIOS+UEFI)
	podman build -t rocola-builder -f image/Containerfile.builder image/
	$(PRUNE_LAYERS)
	cid=$$(podman create rocola-builder /usr/local/bin/build-image.sh /work/rootfs.tar /work/rocola-$(ARCH).img); \
	trap 'podman rm -f $$cid >/dev/null' EXIT; \
	podman cp $(ROOTFS_TAR) $$cid:/work/rootfs.tar && \
	podman start -a $$cid && \
	podman cp $$cid:/work/rocola-$(ARCH).img $(OUT)/rocola-$(ARCH).img

# Corre en un contenedor que no monta nada. Mientras anda, `podman cp <contenedor>:/work/out/. <carpeta>` saca las
# capturas y los registros del momento.
QEMU_TIMEOUT ?= 180
QEMU_TEST = qemu-test.py --out /work/out --image /work/rocola.img --timeout $(QEMU_TIMEOUT) $(if $(QEMU_FALLBACK),--fallback)
.PHONY: qemu-test
qemu-test: ## Prueba la imagen en una PC simulada: arranca por BIOS, UEFI y modo seguro, instala y arranca el disco
	podman build -t rocola-qemu -f image/Containerfile.qemu image/
	mkdir -p "$(OUT)/qemu"
	cid=$$(podman create $(if $(wildcard /dev/kvm),--device /dev/kvm) rocola-qemu bash -ec ' \
		$(QEMU_TEST) live; $(QEMU_TEST) --firmware uefi live; $(QEMU_TEST) --key safe live; \
		$(QEMU_TEST) install; $(QEMU_TEST) --firmware uefi install'); \
	trap 'podman container rm -f $$cid >/dev/null' EXIT; \
	podman cp "$(IMG)" $$cid:/work/rocola.img && \
	{ ok=0; podman start -a $$cid || ok=$$?; podman cp $$cid:/work/out/. "$(OUT)/qemu/"; exit $$ok; }

.PHONY: release
release: ## Copia la imagen como .iso, con su checksum: make release VERSION=vX.Y.Z
	@test -n "$(VERSION)" || { echo "ERROR: pasá VERSION=vX.Y.Z"; exit 1; }
	@test -f "$(IMG)" || { echo "ERROR: no existe $(IMG); corré 'make image' primero"; exit 1; }
	image/package-release.sh "$(IMG)" "$(VERSION)" "$(RELEASE_DIR)"

.PHONY: flash
flash: ## Escribe la imagen al pendrive: make flash DEV=/dev/sdX
	@test -n "$(DEV)" || { echo "ERROR: pasá DEV=/dev/sdX"; exit 1; }
	@echo "ATENCIÓN: esto BORRA $(DEV) por completo."; \
	read -p "Escribí 'si' para continuar: " ok; [ "$$ok" = "si" ] || exit 1
	sudo dd if=$(IMG) of=$(DEV) bs=4M status=progress conv=fsync
	sync

.PHONY: app-run
app-run: ## Corre la UI de la rocola localmente en ventana (requiere un MPD local)
	cd app && ROCOLA_WINDOWED=$${ROCOLA_WINDOWED:-1} uv run python -m rocola

.PHONY: app-deps
app-deps: ## Crea el entorno de desarrollo de la app (uv: pygame-ce, pytest, ruff)
	cd app && uv sync

.PHONY: app-test
app-test: ## Corre los tests de la app (pytest, sin display ni audio)
	cd app && uv run pytest

.PHONY: app-lint
app-lint: ## Lint y formato de la app (ruff)
	cd app && uv run ruff check . && uv run ruff format --check .

.PHONY: theme-assets
theme-assets: ## Pasa los SVG de src/ de cada tema a PNG (Podman; los PNG se commitean)
	app/tools/theme-assets.sh

.PHONY: theme-check
theme-check: ## Revisa contraste, letras con tilde y archivos de los temas: make theme-check [THEME=ambar]
	cd app && uv run python -m rocola.theme check $(or $(THEME),--all)

.PHONY: theme-shots
theme-shots: ## Capturas de cada pantalla en cada tipo de pantalla: make theme-shots THEME=ambar
	app/tools/theme-shots.sh $(or $(THEME),ambar) $(OUT)/shots

.PHONY: theme-videos
theme-videos: ## Filma la rocola con cada tema (necesita ffmpeg): los videos de la landing y del README
	cd app && for t in $(or $(THEME),ambar cromo neon display); do \
		uv run --quiet python tools/theme-video.py $$t ../landing/video es || exit 1; \
		uv run --quiet python tools/theme-video.py $$t ../landing/en/video en || exit 1; \
	done

.PHONY: pc-run
pc-run: ## Abre el programa para Windows y Linux (desktop/rocola_pc.py)
	python3 desktop/rocola_pc.py

.PHONY: pc-test
pc-test: ## Lint y tests del programa para Windows y Linux
	cd desktop && uv run --project ../app ruff check . && uv run --project ../app ruff format --check . && \
		uv run --project ../app pytest -q tests

.PHONY: os-test
os-test: ## Tests de los scripts del SO que corren sin root (import de música, EDID, config de video, discos del live)
	bash os/tests/music-import.sh
	bash os/tests/display-edid.sh
	bash os/tests/display-setup.sh
	bash os/tests/live-disks.sh

.PHONY: clean
clean: ## Borra artefactos de build
	rm -rf $(OUT)
	-podman image rm $(OS_IMAGE) rocola-builder 2>/dev/null || true
