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
        };

        "github.com" = {
          HostName = "ssh.github.com";
          User = "git";
          Port = 443;
          ForwardAgent = true;
        };
      };
    };
  };
}
