{
  pkgs,
  lib,
  config,
  ...
}:
let
  inherit (lib) mkEnableOption mkIf optionalAttrs;
  inherit (pkgs.stdenv.hostPlatform) isDarwin;
  cfg = config.modules.git;
in
{
  options.modules.git = {
    enable = mkEnableOption "git";
  };
  config = mkIf cfg.enable {
    programs.git = {
      enable = true;
      settings = {
        alias = {
          st = "status";
          co = "checkout";
          ci = "commit";
          br = "branch";
          hist = "log --graph --pretty=format:'%C(magenta)%h%Creset -%C(red)%d%Creset %s %C(dim green)(%cr) %C(cyan)<%an>%Creset' --abbrev-commit";
        };
        user = {
          name = "Patrick Hamann";
          email = "patrick.hamann@incident.io";
        };
        core = {
          hooksPath = "~/.git-hooks";
        }
        // optionalAttrs isDarwin {
          # Apple's /usr/bin/ssh is built without a FIDO SecurityKeyProvider,
          # so it can't use the YubiKey ed25519-sk key (modules/ssh). Give
          # git nixpkgs' openssh, which has libfido2; interactive ssh stays
          # Apple's so UseKeychain keeps working.
          sshCommand = "${pkgs.openssh}/bin/ssh";
        };
        init = {
          defaultBranch = "main";
        };
        url = {
          "git@github.com:" = {
            insteadOf = "https://github.com/";
          };
        };
        mergetool = {
          prompt = false;
          keepBackup = false;
        };
      };
      signing = {
        key = "51DEA9FE8BB98BD2";
        signByDefault = true;
      };
      ignores = [
        ".devenv"
        ".direnv"
        ".envrc"
        "flake.lock"
        "flake.nix"
        ".aider*"
      ];
    };
    programs.delta = {
      enable = true;
      enableGitIntegration = true;
      options = {
        navigate = true;
        side-by-side = false;
        line-numbers = true;
        hunk-header-style = "file line-number syntax";
        # Reuse the tmTheme Stylix generates for bat (modules/bat/default.nix
        # enables stylix.targets.bat). delta's syntect engine reads from the
        # same theme path, so it follows the active scheme automatically.
        syntax-theme = "base16-stylix";
      };
    };
  };
}
