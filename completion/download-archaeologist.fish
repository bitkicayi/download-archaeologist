# fish completion for download-archaeologist (and its nickname, archaeologist)

for c in download-archaeologist archaeologist
    complete -c $c -f
    complete -c $c -l lang -x -a "en tr" -d "interface language"
    complete -c $c -l demo -d "dig through a made-up downloads folder instead"
    complete -c $c -s h -l help -d "show help"

    complete -c $c -n __fish_use_subcommand -l version -d "show version"
    complete -c $c -n __fish_use_subcommand -a dig -d "the excavation report (the default)"
    complete -c $c -n __fish_use_subcommand -a sort -d "send finds to their folders"
    complete -c $c -n __fish_use_subcommand -a interview -d "one find at a time, last words first"
    complete -c $c -n __fish_use_subcommand -a undo -d "put the last sort or interview back"
    complete -c $c -n __fish_use_subcommand -a remind -d "count the old finds in one line"

    complete -c $c -n "__fish_seen_subcommand_from dig" -l json -d "every find as json"
    complete -c $c -n "__fish_seen_subcommand_from sort" -l apply -d "actually move them (asks first)"
    complete -c $c -n "__fish_seen_subcommand_from sort undo" -s y -l yes -d "don't ask"
    complete -c $c -n "__fish_seen_subcommand_from sort" -l settle -x -a "1 3 7" -d "leave anything touched in the last days"
    complete -c $c -n "__fish_seen_subcommand_from sort" -l all -d "list every file"
    complete -c $c -n "__fish_seen_subcommand_from interview remind" -l older-than -x -a "30 60 90 180 365" -d "untouched for at least this long"
    complete -c $c -n "__fish_seen_subcommand_from interview" -l copies -d "only files that repeat another one"
    complete -c $c -n "__fish_seen_subcommand_from interview" -l kind -x -a "document image audio video cad code archive installer other" -d "only this kind"
    complete -c $c -n "__fish_seen_subcommand_from interview" -l larger-than -x -a "10mb 100mb 500mb 1gb" -d "only files at least this big"
    complete -c $c -n "__fish_seen_subcommand_from remind" -l notify -d "as a desktop notification"
    complete -c $c -n "__fish_seen_subcommand_from remind" -l weekly -d "do that every monday"
    complete -c $c -n "__fish_seen_subcommand_from remind" -l stop -d "remove the timer"
end
