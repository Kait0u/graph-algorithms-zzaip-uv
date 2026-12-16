//! Experiment suites selectable on the command line of the measurement programs.

use graph_core::utils::experiments::algorithm_configurations::{
    ALGORITHM_CONFIGURATIONS, AlgorithmConfiguration, RQ1_CONFIGURATIONS, RQ2_CONFIGURATIONS,
};

/// Prefix of algorithm identifiers in the RQ1 suite.
const RQ1_ID_PREFIX: &str = "RQ1-";
/// Prefix of algorithm identifiers in the RQ2 suite.
const RQ2_ID_PREFIX: &str = "RQ2-";

/// A set of experiments, chosen explicitly so a campaign is never started by accident.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Suite {
    /// General experiments from Reports 2 and 3.
    General,
    /// RQ1: Bellman-Ford over arcs in different orders.
    Rq1,
    /// RQ2: all-pairs Dijkstra against Floyd-Warshall.
    Rq2,
}

impl Suite {
    /// Every suite with its command-line name.
    const ALL: [(&'static str, Suite); 3] = [
        ("general", Suite::General),
        ("rq1", Suite::Rq1),
        ("rq2", Suite::Rq2),
    ];

    /// Name used on the command line and as a prefix of result directories.
    pub fn name(self) -> &'static str {
        Self::ALL
            .iter()
            .find(|(_, suite)| *suite == self)
            .map(|(name, _)| *name)
            .expect("Every suite is listed in Suite::ALL.")
    }

    /// Algorithm configurations measured by this suite, in report order.
    pub fn configurations(self) -> &'static [AlgorithmConfiguration] {
        match self {
            Suite::General => &ALGORITHM_CONFIGURATIONS,
            Suite::Rq1 => &RQ1_CONFIGURATIONS,
            Suite::Rq2 => &RQ2_CONFIGURATIONS,
        }
    }

    /// Identifier written to the results: the configuration's own, with the suite's prefix.
    pub fn algorithm_id(self, configuration: AlgorithmConfiguration) -> String {
        let prefix: &str = match self {
            Suite::General => "",
            Suite::Rq1 => RQ1_ID_PREFIX,
            Suite::Rq2 => RQ2_ID_PREFIX,
        };
        format!("{prefix}{}", configuration.id())
    }

    /// Reads the suite from the first command-line argument, which is required.
    pub fn from_args(mut args: impl Iterator<Item = String>) -> Result<Suite, String> {
        let available: String = Self::ALL
            .iter()
            .map(|(name, _)| *name)
            .collect::<Vec<&str>>()
            .join(", ");
        let Some(argument) = args.next() else {
            return Err(format!("Missing suite. Available suites: {available}."));
        };
        Self::ALL
            .iter()
            .find(|(name, _)| *name == argument)
            .map(|(_, suite)| *suite)
            .ok_or_else(|| format!("Unknown suite '{argument}'. Available suites: {available}."))
    }
}

#[cfg(test)]
mod tests {
    use super::Suite;

    /// The suite must be given explicitly and match a known name.
    #[test]
    fn suite_is_required_and_must_be_known() {
        let parse = |arguments: &[&str]| {
            Suite::from_args(arguments.iter().map(|argument| argument.to_string()))
        };

        assert_eq!(parse(&["general"]), Ok(Suite::General));
        assert!(parse(&[]).unwrap_err().starts_with("Missing suite"));
        assert!(
            parse(&["rq9"])
                .unwrap_err()
                .starts_with("Unknown suite 'rq9'")
        );
        assert_eq!(Suite::General.name(), "general");
    }
}
