# 6-Rung TP Algorithm Migration Strategy

This document outlines the migration strategy for introducing the 6-rung TP algorithm to existing WHAD users.

## Phase 1: Soft Launch (Week 1-2)

### Goals
- Test algorithm stability in production
- Gather initial feedback from power users
- Ensure no disruption to existing users

### Implementation
1. **Default remains "personalized"** - No changes for existing users
2. **Opt-in via environment variable** - Power users can set `TP_ALGORITHM=6rung`
3. **API parameter support** - Allow per-request algorithm selection
4. **Monitoring** - Track algorithm usage and performance metrics

### Success Metrics
- Zero increase in error rates
- Algorithm generates valid TP ladders for 100% of eligible wallets
- Response time within 10% of personalized algorithm

## Phase 2: A/B Testing (Week 3-4)

### Goals
- Compare algorithm effectiveness
- Measure user satisfaction
- Identify edge cases

### Implementation
1. **Random assignment** - 10% of new users get 6-rung by default
2. **Tracking** - Log which algorithm each user receives
3. **Metrics collection**:
   - TP hit rates
   - Profit capture rates
   - User feedback scores
   - Algorithm decision distribution (COPY_ONLY vs ENABLE_TP)

### Rollback Criteria
- Error rate > 1%
- User complaints > 5
- Performance degradation > 20%

## Phase 3: Gradual Rollout (Week 5-8)

### Goals
- Increase adoption based on A/B test results
- Provide user choice in UI
- Prepare for full availability

### Implementation
1. **UI Toggle** - Add algorithm selector to frontend
2. **User education** - In-app tooltips explaining algorithms
3. **Progressive rollout**:
   - Week 5: 25% default to 6-rung
   - Week 6: 50% default to 6-rung
   - Week 7: 75% default to 6-rung
   - Week 8: Maintain at 75%

### Communication
- Email announcement to active users
- Blog post explaining the new algorithm
- Discord/Telegram announcement

## Phase 4: Full Availability (Week 9+)

### Goals
- Make 6-rung the recommended algorithm
- Maintain personalized as an option
- Optimize based on collected data

### Implementation
1. **Default recommendation** - New users see 6-rung as recommended
2. **Smart selection** - Auto-select algorithm based on:
   - Trade count (< 10 trades → 6-rung)
   - Trading style (high variance → 6-rung)
   - User preference
3. **Continuous improvement** - Tune parameters based on data

## Rollback Plan

At any phase, if critical issues arise:

1. **Immediate**: Set `TP_ALGORITHM=personalized` in production
2. **Within 1 hour**: Deploy hotfix removing 6-rung from UI
3. **Within 24 hours**: Analyze root cause and fix
4. **Communication**: Notify affected users via email/Discord

## Monitoring Checklist

### Technical Metrics
- [ ] API response times
- [ ] Error rates by algorithm
- [ ] Memory usage
- [ ] scipy availability

### Business Metrics
- [ ] Algorithm selection distribution
- [ ] TP recommendation distribution (USE_TP vs COPY_ONLY)
- [ ] User retention by algorithm
- [ ] Support ticket volume

### User Feedback
- [ ] In-app feedback scores
- [ ] Discord/Telegram sentiment
- [ ] Direct user interviews
- [ ] A/B test conversion rates

## Risk Mitigation

### Identified Risks

1. **scipy dependency issues**
   - Mitigation: Fallback calculation implemented
   - Monitor: Log scipy availability

2. **Performance impact**
   - Mitigation: Caching remains effective
   - Monitor: Response time percentiles

3. **User confusion**
   - Mitigation: Clear documentation and UI
   - Monitor: Support ticket categories

4. **Incorrect classifications**
   - Mitigation: Conservative thresholds
   - Monitor: Manual review sample of decisions

## Timeline Summary

- **Week 1-2**: Soft launch (opt-in only)
- **Week 3-4**: A/B testing (10% of new users)
- **Week 5-8**: Gradual rollout (25% → 75%)
- **Week 9+**: Full availability (user choice)

## Success Criteria

The migration is considered successful when:
- 80% of users have tried the 6-rung algorithm
- User satisfaction scores remain stable or improve
- No increase in support tickets
- Performance metrics remain within SLA
- At least 40% of users prefer 6-rung over personalized