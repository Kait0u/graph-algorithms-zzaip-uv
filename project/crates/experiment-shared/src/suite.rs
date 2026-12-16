//! Experiment suites selectable on the command line of the measurement programs.

/// A set of experiments, chosen explicitly so a campaign is never started by accident.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Suite {
    /// General experiments from Reports 2 and 3.
    General,
}

impl Suite {
    /// Every suite with its command-line name.
    const ALL: [(&'static str, Suite); 1] = [("general", Suite::General)];

    /// Name used on the command line and as a prefix of result directories.
    pub fn name(self) -> &'static str {
        Self::ALL
            .iter()
            .find(|(_, suite)| *suite == self)
            .map(|(name, _)| *name)
            .expect("Every suite is listed in Suite::ALL.")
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
