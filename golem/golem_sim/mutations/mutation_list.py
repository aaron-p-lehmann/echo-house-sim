"""Every stage mutation by the name a fight's settings use for it (MUTATIONS)."""


import golem.golem_sim.mutations.mutation
import golem.golem_sim.mutations.blood_mutation
import golem.golem_sim.mutations.mist_mutation
import golem.golem_sim.mutations.heart_mutation
import golem.golem_sim.mutations.wicker_mutation
import golem.golem_sim.mutations.poppets

# name used in a fight's mutations -> class
MUTATIONS: dict[str, type[golem.golem_sim.mutations.mutation.Mutation]] = {
    "blood_mutation": golem.golem_sim.mutations.blood_mutation.BloodMutation,
    "mist_mutation": golem.golem_sim.mutations.mist_mutation.MistMutation,
    "heart_mutation": golem.golem_sim.mutations.heart_mutation.HeartMutation,
    "wicker_mutation": golem.golem_sim.mutations.wicker_mutation.WickerMutation,
    "poppets": golem.golem_sim.mutations.poppets.Poppets,
}
