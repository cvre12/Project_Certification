#import "tables.typ": render-table

#let _has-explicit-roles(team) = {
  team.role-required and team.members.len() > 0 and team.members.all(member => member.role != none and member.role != "")
}

#let render-team-table(team, style) = {
  block(width: 100%)[
    #if _has-explicit-roles(team) {
      let rows = team.members.map(member => (member.full-name, member.role, member.responsibilities))
      render-table(("Name", "Role", "Responsibilities"), rows, style)
    } else {
      let rows = team.members.map(member => (member.full-name, member.responsibilities))
      render-table(("Name", "Responsibilities"), rows, style)
    }
  ]
}
