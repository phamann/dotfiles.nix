{
  pkgs,
  lib,
  config,
  ...
}:
let
  inherit (lib) mkEnableOption mkIf optionalAttrs;
  inherit (pkgs.stdenv.hostPlatform) isDarwin;
  cfg = config.modules.ssh;
in
{
  options.modules.ssh = {
    enable = mkEnableOption "ssh";
  };
  config = mkIf cfg.enable {
    programs.ssh = {
      enable = true;

      enableDefaultConfig = false;

      # HM 26.05 replaced matchBlocks (camelCase) with settings, a freeform
      # attrset keyed by Host pattern using upstream ssh_config(5) directive
      # names. Booleans render as yes/no; SetEnv takes an attrset.
      settings = {
        "*" = {
          SetEnv = {
            TERM = "xterm-256color";
          };
          ControlMaster = "no";
          ControlPath = "~/.ssh/master-%r@%n:%p";
          ControlPersist = "30m";
          ForwardAgent = true;
          AddKeysToAgent = "yes";
          IdentityFile = "~/.ssh/id_ed25519";
        }
        // optionalAttrs isDarwin {
          # Apple's /usr/bin/ssh ranks classical ecdh-sha2-nistp256 first, so
          # sessions (GitHub included) skip the post-quantum hybrids it
          # supports and stay open to harvest-now-decrypt-later. `^` moves
          # them to the head of the defaults, keeping classical fallbacks.
          # Darwin-only: upstream OpenSSH 10+ already prefers mlkem, and an
          # unknown name here is a hard error on an older ssh (e.g. yoda).
          KexAlgorithms = "^mlkem768x25519-sha256,sntrup761x25519-sha512";
          # Apple-only: remember id_ed25519's passphrase in the login
          # keychain. git runs nixpkgs' openssh (modules/git), which doesn't
          # know UseKeychain, so it must be ignored rather than rejected.
          # Renders before UseKeychain (attrs are emitted alphabetically).
          IgnoreUnknown = "UseKeychain";
          UseKeychain = true;
        };

        "github.com" = {
          HostName = "ssh.github.com";
          User = "git";
          Port = 443;
          # YubiKey ed25519-sk resident key (touch to use); recover the
          # handle on a new machine with `ssh-keygen -K`.
          IdentityFile = "~/.ssh/id_ed25519_sk_github";
          # ssh offers agent-loaded keys before any IdentityFile, so with the
          # agent on, id_ed25519 (Host *) always won and the YubiKey was never
          # tried. Without it, keys go in IdentityFile order: YubiKey first,
          # then id_ed25519 as a fallback that needs its passphrase typed, so
          # nothing unattended gets past without a touch. The agent (rex/
          # launchd) can't drive a FIDO key anyway.
          IdentityAgent = "none";
          AddKeysToAgent = "no";
          # Share one connection for ControlPersist (30m, from Host *), so a
          # single touch covers a burst of fetches and pushes.
          ControlMaster = "auto";
          ForwardAgent = true;
        };
      };
    };
  };
}
