# bash completion for download-archaeologist (and its nickname, archaeologist)

_download_archaeologist() {
    local cur prev cmd i
    cur=${COMP_WORDS[COMP_CWORD]}
    prev=${COMP_WORDS[COMP_CWORD-1]}
    cmd=""
    for ((i = 1; i < COMP_CWORD; i++)); do
        case ${COMP_WORDS[i]} in
            --lang|--settle|--older-than|--kind|--larger-than) ((i++)) ;;
            -*) ;;
            *) cmd=${COMP_WORDS[i]}; break ;;
        esac
    done

    case $prev in
        --lang) COMPREPLY=($(compgen -W "en tr" -- "$cur")); return ;;
        --settle) COMPREPLY=($(compgen -W "1 3 7" -- "$cur")); return ;;
        --older-than) COMPREPLY=($(compgen -W "30 60 90 180 365" -- "$cur")); return ;;
        --kind) COMPREPLY=($(compgen -W "document image audio video cad code archive installer other" -- "$cur")); return ;;
        --larger-than) COMPREPLY=($(compgen -W "10mb 100mb 500mb 1gb" -- "$cur")); return ;;
    esac

    local common="--lang --demo -h --help"
    if [[ -z $cmd ]]; then
        COMPREPLY=($(compgen -W "dig sort interview undo remind $common --version" -- "$cur"))
        return
    fi
    local opts=""
    case $cmd in
        dig) opts="--json" ;;
        sort) opts="--apply -y --yes --settle --all" ;;
        interview) opts="--older-than --copies --kind --larger-than" ;;
        undo) opts="-y --yes" ;;
        remind) opts="--older-than --notify --weekly --stop" ;;
    esac
    COMPREPLY=($(compgen -W "$opts $common" -- "$cur"))
}

complete -F _download_archaeologist download-archaeologist archaeologist
